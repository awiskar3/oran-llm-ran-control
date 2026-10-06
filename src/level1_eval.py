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
from oranllm.provenance import bind
from oranllm.llm import LocalModel, load_registry  # noqa: E402
from oranllm.scenarios import CLASSES  # noqa: E402
from oranllm.stats import holm, mcnemar_p, wilson  # noqa: E402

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
# Output budgets. The direct answer needs only a few tokens, but the budget leaves room
# for a short preamble so that a model is not marked invalid merely for being chatty.
MAX_TOKENS_DIRECT = 128
MAX_TOKENS_COT = 320

COT = ("Briefly reason about the evidence (at most 5 sentences), then finish with a final "
       "line of the form 'Answer: <state name>'.")


def build_prompt(sample, cot=False):
    classes = "\n".join(f"- {k}: {v}" for k, v in CLASSES.items())
    return PROMPT.format(report=kpm.to_text(sample["report"]), classes=classes,
                         instruction=COT if cot else DIRECT)


# --- answer parsing ------------------------------------------------------------
# Parser v2 (2026-10-05), rebuilt from the replies of the 12-model v1 run
# (reports/response_analysis.md). v1 matched label substrings anywhere in the
# letters-only text and let the earliest mention win; that was correct on every
# v1 reply, but with a larger output budget it would credit "abnormal" as normal
# and pick the first class of an echoed class list. v2 matches whole words, skips
# negated mentions and refuses to guess between several labels.
PARSER_VERSION = 2

# Spelling variants only: none of v1's speculative synonyms (coverage hole, cell
# edge, overload, ...) occurred in 2400 replies, so they were dropped.
VARIANTS = {"congestion": ["congested"]}


def _words(s):
    """Lower case with '_' and '-' as spaces: slice_imbalance, Slice-Imbalance -> 'slice imbalance'."""
    return re.sub(r"\s+", " ", re.sub(r"[_\-]", " ", s.lower())).strip()


def _label_pattern(name):
    return r"\b" + r"\s+".join(map(re.escape, _words(name).split())) + r"\b"


_PATTERNS = {lab: re.compile("|".join(_label_pattern(n) for n in [lab] + VARIANTS.get(lab, [])))
             for lab in LABELS}
_NEGATION = re.compile(r"\b(?:not|no|rather than|instead of|isn't|is not|than)\s+(?:an?\s+|the\s+)?[\"'*“]*\s*$")
_QUOTES = "\"'*“”`"


def parse_reply(text, cot=False):
    """Map a free-text reply to (label, how); label is None if there is no single answer.

    how: 'exact' (the first line is just a label), 'mention' (exactly one label
    is named), 'quoted' (several are named but exactly one is quoted or bold),
    'ambiguous' (several, none singled out), 'none' (no label), 'empty'.
    """
    t = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    if cot:
        m = re.findall(r"answer\s*[:\-]\s*(.+)", t, flags=re.I)
        if m:
            t = m[-1]
    if not t.strip():
        return None, "empty"
    first = _words(t.strip().splitlines()[0]).strip(_QUOTES + " .:!")
    for lab in LABELS:
        if first == _words(lab):
            return lab, "exact"
    w = _words(t)
    named, quoted = set(), set()
    for lab, pat in _PATTERNS.items():
        for m in pat.finditer(w):
            if _NEGATION.search(w[max(0, m.start() - 30):m.start()]):
                continue
            named.add(lab)
            before, after = w[m.start() - 1:m.start()], w[m.end():m.end() + 1]
            if before and after and before in _QUOTES and after in _QUOTES:
                quoted.add(lab)
    if len(named) == 1:
        return named.pop(), "mention"
    if not named:
        return None, "none"
    if len(quoted) == 1:
        return quoted.pop(), "quoted"
    return None, "ambiguous"


def parse_label(text, cot=False):
    """Map a free-text reply to a label (None if no single label)."""
    return parse_reply(text, cot)[0]


def load_samples():
    if not os.path.exists(DATA):
        sys.exit(f"{DATA} missing - run src/level1_generate.py first")
    return [json.loads(line) for line in open(DATA)]


def evaluate(model_key, samples, registry, cot, threads):
    os.makedirs(OUT_DIR, exist_ok=True)
    tag = model_key + ("__cot" if cot else "")
    path = os.path.join(OUT_DIR, f"{tag}.jsonl")
    bind(path, samples, [build_prompt(s, cot) for s in samples], registry[model_key],
         PARSER_VERSION, MAX_TOKENS_COT if cot else MAX_TOKENS_DIRECT, 4096, threads)
    done = set()
    if os.path.exists(path):
        done = {json.loads(line)["id"] for line in open(path)}
    todo = [s for s in samples if s["id"] not in done]
    print(f"[{tag}] {len(done)} done, {len(todo)} to go", flush=True)
    if not todo:
        return
    with LocalModel(registry[model_key], ctx=4096, threads=threads) as m, open(path, "a") as f:
        for n, s in enumerate(todo, 1):
            budget = MAX_TOKENS_COT if cot else MAX_TOKENS_DIRECT
            r = m.chat(build_prompt(s, cot), max_tokens=budget)
            pred, how = parse_reply(r["text"], cot)
            f.write(json.dumps({"id": s["id"], "label": s["label"], "pred": pred,
                                "correct": pred == s["label"], "parse": how, "parser": PARSER_VERSION,
                                "raw": r["text"], "latency_s": r["latency_s"],
                                "prompt_tokens": r["prompt_tokens"],
                                "completion_tokens": r["completion_tokens"],
                                "finish_reason": r.get("finish_reason"), "max_tokens": budget,
                                "timings": r.get("timings"), "error": r.get("error")}) + "\n")
            f.flush()
            if n % 25 == 0:
                print(f"[{tag}] {n}/{len(todo)}", flush=True)


def rescore(cot_suffix="__cot"):
    """Re-parse every stored reply with the current parser (no model calls).

    The first rescore keeps the original verdict in asrun_pred / asrun_correct /
    asrun_parser, so the report can show the as-run and the current scoring side by side.
    """
    for f in sorted(os.listdir(OUT_DIR)) if os.path.isdir(OUT_DIR) else []:
        if not f.endswith(".jsonl"):
            continue
        path = os.path.join(OUT_DIR, f)
        cot = cot_suffix in f
        rows = [json.loads(line) for line in open(path)]
        changed = 0
        for r in rows:
            if "asrun_pred" not in r:
                r["asrun_pred"], r["asrun_correct"] = r["pred"], r["correct"]
                r["asrun_parser"] = r.get("parser", 1)
            pred, how = parse_reply(r["raw"], cot)
            changed += pred != r["pred"]
            r.update(pred=pred, correct=pred == r["label"], parse=how, parser=PARSER_VERSION)
        with open(path + ".tmp", "w") as out:
            for r in rows:
                out.write(json.dumps(r) + "\n")
        os.replace(path + ".tmp", path)
        print(f"[{f[:-6]}] re-parsed {len(rows)} replies, {changed} predictions changed", flush=True)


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
           "invalid": df.pred.isna().mean(),
           # accuracy among parseable answers: separates diagnosis from answer-format failures
           "acc_valid": df.correct[df.pred.notna()].mean() if df.pred.notna().any() else math.nan,
           # share of the most frequent prediction: near 1 = the model gives one label to everything
           "top_label": df.pred.value_counts(normalize=True).max() if df.pred.notna().any() else math.nan}
    if "finish_reason" in df:
        row["cut_off"] = (df.finish_reason == "length").mean()  # replies stopped by the token budget
    for lab in LABELS:
        g = df[df.label == lab]
        row[f"recall_{lab}"] = g.correct.mean() if len(g) else math.nan
    return row


def report(samples, registry):
    ids = {s["id"] for s in samples}
    rows, runs, asrun = [], {}, []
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
        if len(df) < len(ids):  # never compare a partial run silently
            print(f"WARNING: {tag} has {len(df)} of {len(ids)} answers; its row is marked incomplete")
            tag_shown = f"{tag} (INCOMPLETE {len(df)}/{len(ids)})"
        else:
            tag_shown = tag
        runs[tag] = df.set_index("id")
        fam = registry.get(key, {}).get("family", "?")
        rows.append({"model": tag_shown, "family": fam, **score(df),
                     "sec_per_sample": df.latency_s.mean()})
        if "asrun_pred" in df:
            asrun.append({"model": tag, "asrun_acc": df.asrun_correct.mean(),
                          "asrun_invalid": df.asrun_pred.isna().mean(),
                          "acc": df.correct.mean(), "invalid": df.pred.isna().mean(),
                          "changed_preds": int((df.asrun_pred.fillna("-") != df.pred.fillna("-")).sum())})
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
    if not pairs.empty:  # several fine-tune/base pairs are tested: Holm-adjust the p-values
        pairs["holm_p"] = holm(pairs.mcnemar_p.tolist())

    counts = pd.Series([s["label"] for s in samples]).value_counts().to_dict()
    md = ["# Level 1 — KPM interpretation results", "",
          f"{len(samples)} scenarios {counts}. Hit = exact label match.", "",
          table.to_markdown(index=False, floatfmt=".3f"), ""]
    if not pairs.empty:
        md += ["## Fine-tuned vs. base (paired, exact McNemar)", "",
               pairs.to_markdown(index=False, floatfmt=".3f"), ""]
    if asrun:
        md += [f"## As run vs. current parser (v{PARSER_VERSION})", "",
               "asrun = the scoring recorded when the model answered; changed_preds = answers whose "
               "parsed label differs.", "",
               pd.DataFrame(asrun).to_markdown(index=False, floatfmt=".3f"), ""]
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "summary.md"), "w") as f:
        f.write("\n".join(md))
    table.to_csv(os.path.join(OUT_DIR, "summary.csv"), index=False)
    print("\n".join(md))


def main():
    global DATA, OUT_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=DATA)
    ap.add_argument("--out-dir", default=OUT_DIR)
    ap.add_argument("--models", default="")
    ap.add_argument("--cot", action="store_true", help="let the model reason before answering")
    ap.add_argument("--threads", type=int, default=int(os.environ.get("LLM_THREADS", "6")))
    ap.add_argument("--show-prompt", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--rescore", action="store_true",
                    help="re-parse all stored replies with the current parser, then report")
    args = ap.parse_args()

    DATA, OUT_DIR = args.data, args.out_dir
    samples = load_samples()
    if args.show_prompt:
        print(build_prompt(samples[0], args.cot))
        return
    registry = load_registry()
    if args.rescore:
        rescore()
    elif not args.report:
        for key in [k for k in args.models.split(",") if k]:
            evaluate(key, samples, registry, args.cot, args.threads)
    report(samples, registry)


if __name__ == "__main__":
    main()
