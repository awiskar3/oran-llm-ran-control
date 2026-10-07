#!/usr/bin/env python3
"""Bring answers recorded under an old token budget up to the current one.

The v1 run used 12 output tokens for L1 and 256 for L2; the evaluators now use
level1_eval.MAX_TOKENS_DIRECT and level2_eval.MAX_TOKENS. Decoding is greedy
with a fixed seed, so a reply that stopped by itself within the old budget would
be identical under a larger one: only replies that used the whole old budget can
change. For every row without a "max_tokens" field (= written under the old
budget) this script counts the reply's tokens with the model's own tokenizer and
re-asks the model only if the reply reached the old cap.

  * re-asked rows keep the old reply in "raw_old" and the old verdict in the
    as-run fields used by --rescore (L1: asrun_pred/asrun_correct, L2: asrun);
  * L2 rows that change lose their scores: run
    `src/level2_eval.py --phase simulate --models ...` afterwards;
  * every old row gets "max_tokens_was".

    python scripts/requery_truncated.py --level 1 --dry-run      # count only
    python scripts/requery_truncated.py --level 2 --models qwen2.5-7b

--dry-run still loads each model (for its tokenizer) but sends no prompt; with
LLM_NGL=0 it runs on the CPU. Do not run it on a file that an evaluation is
still appending to.
"""

import argparse
import json
import os
import sys

import requests

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))
import level1_eval as l1  # noqa: E402
import level2_eval as l2  # noqa: E402
from oranllm.llm import load_registry, open_model  # noqa: E402

OLD_CAP = {1: 12, 2: 256}


def n_tokens(model, text):
    r = requests.post(model.url + "/tokenize", json={"content": text, "add_special": False}, timeout=60)
    r.raise_for_status()
    return len(r.json()["tokens"])


def requery_row(level, m, r, item):
    """Ask again with the current budget and update the row in place."""
    if level == 1:
        r.setdefault("asrun_pred", r["pred"])
        r.setdefault("asrun_correct", r["correct"])
        r.setdefault("asrun_parser", r.get("parser", 1))
        out = m.chat(l1.build_prompt(item), max_tokens=l1.MAX_TOKENS_DIRECT)
        pred, how = l1.parse_reply(out["text"])
        r.update(pred=pred, correct=pred == r["label"], parse=how, parser=l1.PARSER_VERSION,
                 max_tokens=l1.MAX_TOKENS_DIRECT)
    else:
        r.setdefault("asrun", {**{k: r.get(k) for k in l2.ASRUN_KEYS}, "parser": r.get("parser", 1)})
        out = m.chat(l2.build_prompt(item), max_tokens=l2.MAX_TOKENS)
        for k in l2.SCORE_KEYS:
            r.pop(k, None)
        r.update(l2.parse_answer(out["text"], item), max_tokens=l2.MAX_TOKENS)
    r.update(raw_old=r["raw"], raw=out["text"], latency_s=out["latency_s"],
             prompt_tokens=out["prompt_tokens"], completion_tokens=out["completion_tokens"],
             finish_reason=out.get("finish_reason"), error=out.get("error"))


def process(level, key, registry, items, threads, dry_run):
    out_dir = l1.OUT_DIR if level == 1 else l2.OUT_DIR
    path = os.path.join(out_dir, f"{key}.jsonl")
    rows = [json.loads(line) for line in open(path)]
    old = [r for r in rows if "max_tokens" not in r and "max_tokens_was" not in r]
    if not old:
        print(f"[L{level} {key}] no rows from the old budget", flush=True)
        return 0
    cap, hit = OLD_CAP[level], 0
    ctx = 4096 if level == 1 else 8192
    with open_model(registry[key], ctx=ctx, threads=threads) as m:
        for r in old:
            # >= cap - 1 leaves a token of slack for whitespace the server strips
            if r.get("error") or n_tokens(m, r["raw"] or "") < cap - 1:
                continue
            hit += 1
            if not dry_run:
                r["max_tokens_was"] = cap
                requery_row(level, m, r, items[r["id"]])
    if not dry_run:
        for r in old:
            r.setdefault("max_tokens_was", cap)
        with open(path + ".tmp", "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        os.replace(path + ".tmp", path)
    verb = "would be re-asked" if dry_run else "re-asked"
    print(f"[L{level} {key}] {len(old)} rows from the old budget, {hit} hit the {cap}-token cap "
          f"and {verb}", flush=True)
    return hit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, choices=(1, 2), required=True)
    ap.add_argument("--models", default="", help="comma-separated keys (default: every stored run)")
    ap.add_argument("--threads", type=int, default=int(os.environ.get("LLM_THREADS", "6")))
    ap.add_argument("--dry-run", action="store_true", help="count the cut-off replies, ask nothing")
    args = ap.parse_args()
    out_dir = l1.OUT_DIR if args.level == 1 else l2.OUT_DIR
    keys = [k for k in args.models.split(",") if k] or sorted(
        f[:-6] for f in os.listdir(out_dir) if f.endswith(".jsonl") and "__" not in f)
    if args.level == 1:
        items = {s["id"]: s for s in l1.load_samples()}
    else:
        items = {t["id"]: t for t in l2.load_tasks(l2.DATA)}
    registry = load_registry()
    total = sum(process(args.level, k, registry, items, args.threads, args.dry_run) for k in keys)
    print(f"total: {total} replies hit the old cap", flush=True)


if __name__ == "__main__":
    main()
