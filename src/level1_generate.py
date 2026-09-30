#!/usr/bin/env python3
"""Generate the Level-1 (data interpretation) benchmark.

For every class, sample randomised scenarios, simulate them with ns-3/5G-LENA,
keep the ones whose intended root cause is visible in the KPIs, and stop once
`--per-class` valid samples exist. Output: data/level1/scenarios.jsonl
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oranllm import kpm, scenarios, sim  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=40)
    ap.add_argument("--max-seed", type=int, default=150)
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--out", default="data/level1/scenarios.jsonl")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    samples, rejected = [], 0
    for label in scenarios.CLASSES:
        valid, seed = [], 1
        while len(valid) < args.per_class and seed <= args.max_seed:
            need = args.per_class - len(valid)
            n = min(args.batch, max(need + need // 2, 2))
            seeds = list(range(seed, seed + n))
            seed += n
            specs = [scenarios.sample(label, s) for s in seeds]
            results = sim.run_many([scenarios.sim_params(p) for p in specs], workers=args.workers)
            for s, p, r in zip(seeds, specs, results):
                if "error" in r:
                    print(f"  {label}/{s}: sim error {r['error'][:120]}")
                    rejected += 1
                    continue
                summ = kpm.summary(r)
                if not kpm.symptoms_match(label, summ):
                    rejected += 1
                    continue
                if len(valid) < args.per_class:
                    valid.append({"id": f"{label}-{s}", "label": label, "seed": s,
                                  "scenario": p, "summary": summ, "report": r})
            print(f"{label}: {len(valid)}/{args.per_class} valid (seeds tried up to {seed - 1})",
                  flush=True)
        samples += valid

    with open(args.out, "w") as f:
        for s in samples:
            f.write(json.dumps(s) + "\n")
    print(f"wrote {len(samples)} samples ({rejected} rejected) -> {args.out}")


if __name__ == "__main__":
    main()
