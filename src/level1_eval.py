#!/usr/bin/env python3
"""Level 1: can an LLM interpret RAN measurement data?

Each sample in data/level1/scenarios.jsonl is one ns-3/5G-LENA simulation
whose root cause (label) is known by construction and verified to be visible
in the KPIs (see oranllm/kpm.py:symptoms_match). The LLM sees only the
per-UE E2SM-KPM-style report, never the configuration or UE distances, and
must pick one of five network states.

A hit is an exact label match. We report accuracy (Wilson 95% CI), macro-F1,
per-class recall, the invalid-answer rate and the confusion matrix, plus a
paired McNemar test for each fine-tuned model vs. its base model.

Reference points (no LLM):
  * majority class (= chance, 0.20 with balanced classes)
  * decision tree on per-slice KPM aggregates, stratified 5-fold CV,
    i.e. how separable the classes are from the same data the LLM sees.
  * decision tree on the cell count only: a leakage check that should stay
    at chance, since every class has half 2-cell and half 3-cell scenarios.

    python src/level1_eval.py --show-prompt                 # print one prompt, no model
    python src/level1_eval.py --models qwen2.5-7b,qwen2.5-7b-oransight
    python src/level1_eval.py --models qwen2.5-7b --cot     # reasoning before answering
    python src/level1_eval.py --report
"""

import argparse
import json
import math
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oranllm import kpm  # noqa: E402
from oranllm.llm import LocalModel, load_registry  # noqa: E402
from oranllm.scenarios import CLASSES  # noqa: E402
from oranllm.stats import mcnemar_p, wilson  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(REPO, "data", "level1", "scenarios.jsonl")
OUT_DIR = os.path.join(REPO, "results", "level1")
LABELS = list(CLASSES)

PROMPT = """You are an O-RAN RAN analytics expert working as an rApp in the Non-RT RIC.
Below is a downlink E2SM-KPM measurement report collected from a 5G NR network
(28 GHz, beamforming). Each row is one UE. Slice "urllc" carries small low-latency
packets on carrier 1; slice "embb" carries large best-effort packets on carrier 2.

{report}

Possible network states:
{classes}

Which single network state best explains this report?
{instruction}"""

DIRECT = ("Respond with only the state name, exactly as written above "
          "(one of: " + ", ".join(CLASSES) + ").")
COT = ("Briefly reason about the evidence (at most 5 sentences), then finish with a final "
       "line of the form 'Answer: <state name>'.")


def build_prompt(sample, cot=False):
    classes = "\n".join(f"- {k}: {v}" for k, v in CLASSES.items())
    return PROMPT.format(report=kpm.to_text(sample["report"]), classes=classes,
                         instruction=COT if cot else DIRECT)


def _norm(s):
    return re.sub(r"[^a-z]", "", s.lower())


def parse_label(text, cot=False):
    """Map a free-text reply to a label (None if no/ambiguous label)."""
    t = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    if cot:
        m = re.findall(r"answer\s*[:\-]\s*(.+)", t, flags=re.I)
        if m:
            t = m[-1]
    nt = _norm(t)
    aliases = {lab: [_norm(lab)] for lab in LABELS}
    aliases["coverage"] += ["coverageproblem", "coveragehole", "celledge"]
    aliases["interference"] += ["intercellinterference"]
    aliases["slice_imbalance"] += ["sliceresourceimbalance"]
    aliases["congestion"] += ["overload", "congested"]
    hits = []
    for lab, names in aliases.items():
        pos = [nt.find(n) for n in names if n in nt]
        if pos:
            hits.append((min(pos), lab))
    if not hits:
        return None
    return min(hits)[1]  # earliest mention wins


def load_samples():
    if not os.path.exists(DATA):
        sys.exit(f"{DATA} missing - run src/level1_generate.py first")
    return [json.loads(line) for line in open(DATA)]


def evaluate(model_key, samples, registry, cot, threads):
    os.makedirs(OUT_DIR, exist_ok=True)
    tag = model_key + ("__cot" if cot else "")
    path = os.path.join(OUT_DIR, f"{tag}.jsonl")
    done = set()
    if os.path.exists(path):
        done = {json.loads(line)["id"] for line in open(path)}
    todo = [s for s in samples if s["id"] not in done]
    print(f"[{tag}] {len(done)} done, {len(todo)} to go", flush=True)
    if not todo:
        return
    with LocalModel(registry[model_key], ctx=4096, threads=threads) as m, open(path, "a") as f:
        for n, s in enumerate(todo, 1):
            r = m.chat(build_prompt(s, cot), max_tokens=320 if cot else 12)
            pred = parse_label(r["text"], cot)
            f.write(json.dumps({"id": s["id"], "label": s["label"], "pred": pred,
                                "correct": pred == s["label"], "raw": r["text"],
                                "latency_s": r["latency_s"],
                                "prompt_tokens": r["prompt_tokens"],
                                "error": r.get("error")}) + "\n")
            f.flush()
            if n % 25 == 0:
                print(f"[{tag}] {n}/{len(todo)}", flush=True)


FEATURES = ["n_cells", "rsrp", "sinr", "mcs", "bler", "nbr_gap",
            "urllc_thr_ratio", "urllc_loss", "urllc_delay",
            "embb_thr_ratio", "embb_loss", "embb_delay"]


def tree_baseline(samples, features=FEATURES):
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    from sklearn.tree import DecisionTreeClassifier
    X = pd.DataFrame([s["summary"] for s in samples]).reindex(columns=features)
    X = X.fillna({"nbr_gap": 99}).fillna(-1)   # no neighbour => large gap; no data => -1
    y = [s["label"] for s in samples]
    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    pred = cross_val_predict(DecisionTreeClassifier(max_depth=4, random_state=0), X, y, cv=cv)
    return pd.DataFrame({"id": [s["id"] for s in samples], "label": y, "pred": pred,
                         "correct": [a == b for a, b in zip(y, pred)]})


def score(df):
    from sklearn.metrics import f1_score
    k, n = int(df.correct.sum()), len(df)
    lo, hi = wilson(k, n)
    pred = df.pred.fillna("INVALID")
    row = {"n": n, "accuracy": k / n if n else math.nan, "ci95": f"[{lo:.3f}, {hi:.3f}]",
           "macro_f1": f1_score(df.label, pred, labels=LABELS, average="macro", zero_division=0),
           "invalid": df.pred.isna().mean()}
    for lab in LABELS:
        g = df[df.label == lab]
        row[f"recall_{lab}"] = g.correct.mean() if len(g) else math.nan
    return row


def report(samples, registry):
    ids = {s["id"] for s in samples}
    rows, runs = [], {}
    base = tree_baseline(samples)
    rows.append({"model": "decision-tree (5-fold CV)", "family": "baseline", **score(base)})
    cells_only = tree_baseline(samples, ["n_cells"])
    rows.append({"model": "cell-count only (leakage check)", "family": "baseline",
                 **score(cells_only)})
    rows.append({"model": "majority class", "family": "baseline",
                 **score(base.assign(pred=base.label.mode()[0],
                                     correct=base.label == base.label.mode()[0]))})
    for f in sorted(os.listdir(OUT_DIR)) if os.path.isdir(OUT_DIR) else []:
        if not f.endswith(".jsonl"):
            continue
        tag = f[:-6]
        key = tag.split("__")[0]
        df = pd.DataFrame([json.loads(line) for line in open(os.path.join(OUT_DIR, f))])
        df = df[df.id.isin(ids)].drop_duplicates("id")
        runs[tag] = df.set_index("id")
        fam = registry.get(key, {}).get("family", "?")
        rows.append({"model": tag, "family": fam, **score(df),
                     "sec_per_sample": df.latency_s.mean()})
        cm = pd.crosstab(df.label, df.pred.fillna("INVALID")).reindex(index=LABELS, fill_value=0)
        cm.to_csv(os.path.join(OUT_DIR, f"confusion_{tag}.csv"))
    table = pd.DataFrame(rows)

    pairs = []
    for tag, df in runs.items():
        key, _, suffix = tag.partition("__")
        b = registry.get(key, {}).get("base")
        btag = b + ("__" + suffix if suffix else "") if b else None
        if btag in runs:
            common = df.index.intersection(runs[btag].index)
            a_ok = runs[btag].loc[common].correct.astype(bool).tolist()
            f_ok = df.loc[common].correct.astype(bool).tolist()
            p, n01, n10 = mcnemar_p(a_ok, f_ok)
            pairs.append({"fine_tuned": tag, "base": btag, "n": len(common),
                          "base_acc": sum(a_ok) / len(common), "ft_acc": sum(f_ok) / len(common),
                          "ft_only_correct": n01, "base_only_correct": n10, "mcnemar_p": p})
    pairs = pd.DataFrame(pairs)

    counts = pd.Series([s["label"] for s in samples]).value_counts().to_dict()
    md = ["# Level 1 — KPM interpretation results", "",
          f"{len(samples)} scenarios {counts}. Hit = exact label match.", "",
          table.to_markdown(index=False, floatfmt=".3f"), ""]
    if not pairs.empty:
        md += ["## Fine-tuned vs. base (paired, exact McNemar)", "",
               pairs.to_markdown(index=False, floatfmt=".3f"), ""]
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "summary.md"), "w") as f:
        f.write("\n".join(md))
    table.to_csv(os.path.join(OUT_DIR, "summary.csv"), index=False)
    print("\n".join(md))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="")
    ap.add_argument("--cot", action="store_true", help="let the model reason before answering")
    ap.add_argument("--threads", type=int, default=int(os.environ.get("LLM_THREADS", "6")))
    ap.add_argument("--show-prompt", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    samples = load_samples()
    if args.show_prompt:
        print(build_prompt(samples[0], args.cot))
        return
    registry = load_registry()
    if not args.report:
        for key in [k for k in args.models.split(",") if k]:
            evaluate(key, samples, registry, args.cot, args.threads)
    report(samples, registry)


if __name__ == "__main__":
    main()
