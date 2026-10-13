#!/usr/bin/env python3
"""Level 0: O-RAN knowledge (multiple-choice QA on ORANBench).

ORANBench (HF: prnshv/ORANBench, MIT) is the 1,500-question subset of
ORAN-Bench-13K (arXiv 2407.06245) used by ORANSight-2.0 (arXiv 2503.05200):
500 easy / 500 medium / 500 hard, four options each.

We evaluate a seeded, stratified sample (default 150 per difficulty) with
greedy decoding and a zero-shot prompt that asks for the option number only.
Every answer is appended to results/level0/<model>.jsonl, so interrupted runs
resume where they stopped.

    python src/level0_eval.py --models gemma2-2b,gemma2-2b-oransight
    python src/level0_eval.py --report          # summary tables only
"""

import argparse
import json
import math
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oranllm.provenance import bind
from oranllm.llm import LocalModel, load_registry  # noqa: E402
from oranllm.stats import mcnemar_p, wilson  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH = os.path.join(REPO, "data", "level0", "ORANBench", "data", "train-00000-of-00001.parquet")
OUT_DIR = os.path.join(REPO, "results", "level0")

PROMPT = """You are an expert in O-RAN (Open Radio Access Network) specifications.
Answer the following multiple-choice question about O-RAN.

Question: {question}

Options:
{options}

Respond with only the number (1, 2, 3 or 4) of the correct option."""


def load_questions(per_level, seed):
    if not os.path.exists(BENCH):
        from huggingface_hub import hf_hub_download
        hf_hub_download("prnshv/ORANBench", "data/train-00000-of-00001.parquet",
                        repo_type="dataset", local_dir=os.path.join(REPO, "data", "level0", "ORANBench"))
    df = pd.read_parquet(BENCH).reset_index().rename(columns={"index": "qid"})
    parts = [g.sample(n=min(per_level, len(g)), random_state=seed)
             for _, g in df.groupby("difficulty")]
    return pd.concat(parts).sort_values("qid").reset_index(drop=True)


def format_options(choices):
    # Choices already carry "1. ", "2. " ... prefixes; normalise just in case.
    out = []
    for i, c in enumerate(choices, 1):
        c = re.sub(r"^\s*\d+\.\s*", "", str(c))
        out.append(f"{i}. {c}")
    return "\n".join(out)


def parse_answer(text):
    """First standalone digit 1-4 in the reply -> 0-based index, else None."""
    t = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    m = re.search(r"(?<![\d.])([1-4])(?![\d])", t)
    return int(m.group(1)) - 1 if m else None


def evaluate(model_key, questions, registry, threads):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{model_key}.jsonl")
    items = json.loads(questions.to_json(orient="records"))
    bind(path, items, [PROMPT.format(question=q.question, options=format_options(q.choices))
                       for _, q in questions.iterrows()], registry[model_key], "l0-v1", 8, 2048, threads)
    done = set()
    if os.path.exists(path):
        with open(path) as f:
            done = {json.loads(line)["qid"] for line in f}
    todo = questions[~questions.qid.isin(done)]
    print(f"[{model_key}] {len(done)} done, {len(todo)} to go", flush=True)
    if todo.empty:
        return
    with LocalModel(registry[model_key], ctx=2048, threads=threads) as m, open(path, "a") as f:
        for n, (_, q) in enumerate(todo.iterrows(), 1):
            prompt = PROMPT.format(question=q.question, options=format_options(q.choices))
            r = m.chat(prompt, max_tokens=8)
            pred = parse_answer(r["text"])
            rec = {"qid": int(q.qid), "difficulty": q.difficulty, "answer": int(q.answer),
                   "pred": pred, "correct": pred == int(q.answer), "raw": r["text"],
                   "latency_s": r["latency_s"], "prompt_tokens": r["prompt_tokens"]}
            f.write(json.dumps(rec) + "\n")
            f.flush()
            if n % 50 == 0:
                print(f"[{model_key}] {n}/{len(todo)}", flush=True)


def report(questions, registry):
    qids = set(questions.qid)
    rows, per_model = [], {}
    for key, spec in registry.items():
        path = os.path.join(OUT_DIR, f"{key}.jsonl")
        if not os.path.exists(path):
            continue
        df = pd.DataFrame([json.loads(line) for line in open(path)])
        df = df[df.qid.isin(qids)].drop_duplicates("qid")
        if len(df) < len(qids):
            print(f"note: {key} incomplete ({len(df)}/{len(qids)})")
        per_model[key] = df.set_index("qid")
        row = {"model": key, "family": spec["family"], "n": len(df)}
        for d in ("easy", "medium", "hard"):
            g = df[df.difficulty == d]
            row[d] = g.correct.mean() if len(g) else math.nan
        k = int(df.correct.sum())
        lo, hi = wilson(k, len(df))
        row.update(overall=df.correct.mean(), ci95=f"[{lo:.3f}, {hi:.3f}]",
                   macro=pd.Series([row["easy"], row["medium"], row["hard"]]).mean(),
                   invalid=df.pred.isna().mean(),
                   sec_per_q=df.latency_s.mean())
        rows.append(row)
    if not rows:
        print("no results yet")
        return
    table = pd.DataFrame(rows).sort_values("overall", ascending=False)

    pairs = []
    for key, spec in registry.items():
        base = spec.get("base")
        if base and key in per_model and base in per_model:
            common = per_model[key].index.intersection(per_model[base].index)
            a = per_model[base].loc[common].correct.astype(bool).values
            b = per_model[key].loc[common].correct.astype(bool).values
            p, n01, n10 = mcnemar_p(a, b)
            pairs.append({"fine_tuned": key, "base": base, "n": len(common),
                          "base_acc": a.mean(), "ft_acc": b.mean(), "delta": b.mean() - a.mean(),
                          "ft_only_correct": n01, "base_only_correct": n10, "mcnemar_p": p})
    pairs = pd.DataFrame(pairs)

    fmt = {c: "{:.3f}".format for c in ("easy", "medium", "hard", "overall", "macro", "invalid",
                                         "base_acc", "ft_acc", "delta", "mcnemar_p")}
    fmt["sec_per_q"] = "{:.2f}".format
    md = ["# Level 0 — ORANBench results", "",
          f"{len(qids)} questions ({questions.difficulty.value_counts().to_dict()}), zero-shot, greedy, "
          "Q4_K_M GGUF via llama.cpp on CPU. Chance = 0.25.", "",
          table.to_markdown(index=False, floatfmt=".3f"), ""]
    if not pairs.empty:
        md += ["## Fine-tuned vs. base (paired, exact McNemar)", "",
               pairs.to_markdown(index=False, floatfmt=".3f"), ""]
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "summary.md"), "w") as f:
        f.write("\n".join(md))
    table.to_csv(os.path.join(OUT_DIR, "summary.csv"), index=False)
    print(table.to_string(index=False, formatters=fmt))
    if not pairs.empty:
        print()
        print(pairs.to_string(index=False, formatters=fmt))


def main():
    global OUT_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=OUT_DIR)
    ap.add_argument("--models", default="", help="comma-separated keys from configs/models.yaml")
    ap.add_argument("--per-level", type=int, default=150)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--threads", type=int, default=int(os.environ.get("LLM_THREADS", "6")))
    ap.add_argument("--report", action="store_true", help="only print the summary")
    args = ap.parse_args()

    OUT_DIR = args.out_dir
    registry = load_registry()
    questions = load_questions(args.per_level, args.seed)
    if not args.report:
        for key in [k for k in args.models.split(",") if k]:
            evaluate(key, questions, registry, args.threads)
    report(questions, registry)


if __name__ == "__main__":
    main()
