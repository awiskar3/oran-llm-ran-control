#!/usr/bin/env python3
"""Build the Level-2 v2 dataset: difficulty-weighted questions on the v1 networks.

Design and its statistical checks: reports/level2planning/v2_difficulty_weighting.md.

    python src/level2_v2_build.py pool     # data/level2/pool.jsonl     (needs data/sim_cache/)
    python src/level2_v2_build.py select   # data/level2/tasks_v2.jsonl (needs only committed files)

pool: for each v1 network, rebuild the whole goal pool (same rule as v1: the
  no-op robustly fails the goal, some oracle config robustly meets it without
  harm) from cached simulations, and store every goal's per-config outcome, k
  (configs that succeed), k_robust, n (all oracle configs, errors count as
  failures) and the weight w = -log2((k + 1) / (n + 2)). It never simulates:
  a cache miss aborts, because a miss means the simulator or the cache changed.

select: the frozen question set. One goal per network, drawn with v1's seeded
  rule (choose_intent), so the questions are v1's and v1 answers stay valid;
  each task gets a `difficulty` block and a summary of its network's pool.
  The weights are computed here, once; the evaluator only reads them (R8).
"""

import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oranllm import intents, sim  # noqa: E402
import level2_generate as gen  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V1 = os.path.join(REPO, "data", "level2", "tasks.jsonl")
POOL = os.path.join(REPO, "data", "level2", "pool.jsonl")
V2 = os.path.join(REPO, "data", "level2", "tasks_v2.jsonl")

# Sensitivity tiers (share of oracle configs that succeed): hard < 5% <= medium < 20% <= easy.
TIERS = [(0.05, "hard", 3), (0.20, "medium", 2), (math.inf, "easy", 1)]


def weight(k, n):
    """Surprisal of a blind pick, Laplace-smoothed."""
    return -math.log2((k + 1) / (n + 2))


def tier(k, n):
    return next((name, w) for lim, name, w in TIERS if k / n < lim)


def difficulty(rows):
    n = len(rows)
    k = sum(bool(r.get("success")) for r in rows)
    kr = sum(bool(r.get("robust")) for r in rows)
    name, tw = tier(k, n)
    return {"k": k, "k_robust": kr, "n": n, "share": k / n, "w": weight(k, n),
            "w_robust": weight(kr, n), "tier": name, "w_tier": tw}


def network_params(t):
    """Simulation params of a v1 network: no-op, oracle configs, noise probes."""
    env = t["env"]
    return ([{**env, **t["knobs"]}], [{**env, **c["knobs"]} for c in t["candidates"]],
            [{**gen.shift_start(env, ms), **t["knobs"]} for ms in intents.NOISE_SHIFTS_MS])


def build_pool(tasks, workers):
    params = [network_params(t) for t in tasks]
    flat = [p for ps in params for group in ps for p in group]
    missing = sum(not os.path.exists(os.path.join(sim.CACHE_DIR, sim.key(p) + ".json")) for p in flat)
    if missing:
        sys.exit(f"{missing}/{len(flat)} simulations are not in {sim.CACHE_DIR}; the pool must come from "
                 "the cache that produced data/level2/tasks.jsonl (see v2_difficulty_weighting.md).")
    reports = iter(sim.run_many(flat, workers=workers))
    out = []
    for t, (noop_p, cand_p, probe_p) in zip(tasks, params):
        noop = next(reports)
        cand = gen.candidates([c["knobs"] for c in t["candidates"]], [next(reports) for _ in cand_p])
        probes = [next(reports) for _ in probe_p]
        if "error" in noop or any("error" in p for p in probes):
            sys.exit(f"{t['id']}: cached no-op or probe is an error")
        goals = []
        for fam, xs in gen.goal_pool(t["env_type"], t["starved_slice"], noop, cand, probes).items():
            margin = intents.noise(fam, noop, probes)
            for x in xs:
                it = intents.make(fam, x)
                rows = gen.goal_rows(it, cand, noop, margin)
                goals.append({**it, "text": intents.text(it), "margin": margin,
                              "probe_values": [intents.value(it, p) for p in probes],
                              **difficulty(rows), "outcomes": rows})
        out.append({"id": t["id"], "env_type": t["env_type"], "goals": goals})
    return out


def select(tasks, pool):
    by_id = {p["id"]: p for p in pool}
    out, changed = [], []
    for t in tasks:
        goals = by_id[t["id"]]["goals"]
        options = {}
        for g in goals:
            options.setdefault(g["family"], []).append(g["threshold"])
        it = gen.choose_intent(t["id"], options)
        g = next(g for g in goals if (g["family"], g["threshold"]) == (it["family"], it["threshold"]))
        rows = [{"knobs": c["knobs"], **o, **({} if o.get("error") else {"summary": c["summary"]})}
                for c, o in zip(t["candidates"], g["outcomes"])]
        task = gen.assemble_task(t["id"], t["env_type"], t["seed"], t["starved_slice"], t["env"], t["knobs"],
                                 t["noop"]["report"], it, g["margin"], g["probe_values"], rows)
        if task != t:
            changed.append(t["id"])
        task["difficulty"] = {k: v for k, v in g.items() if k in (
            "k", "k_robust", "n", "share", "w", "w_robust", "tier", "w_tier")}
        task["pool"] = [{k: v for k, v in x.items() if k not in ("outcomes", "probe_values", "text")}
                        for x in goals]
        out.append(task)
    return out, changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("pool", "select"))
    ap.add_argument("--v1", default=V1)
    ap.add_argument("--pool", default=POOL)
    ap.add_argument("--out", default=V2)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    tasks = [json.loads(line) for line in open(args.v1)]

    if args.step == "pool":
        pool = build_pool(tasks, args.workers)
        with open(args.pool, "w") as f:
            for p in pool:
                f.write(json.dumps(p) + "\n")
        sizes = [len(p["goals"]) for p in pool]
        print(f"{sum(sizes)} goals over {len(pool)} networks ({min(sizes)}-{max(sizes)} per network, "
              f"{sizes.count(1)} with one) -> {args.pool}")
        return

    pool = [json.loads(line) for line in open(args.pool)]
    out, changed = select(tasks, pool)
    with open(args.out, "w") as f:
        for t in out:
            f.write(json.dumps(t) + "\n")
    w = [t["difficulty"]["w"] for t in out]
    tiers = {}
    for t in out:
        tiers[t["difficulty"]["tier"]] = tiers.get(t["difficulty"]["tier"], 0) + 1
    print(f"{len(out)} questions -> {args.out}; sum w = {sum(w):.2f}, range {min(w):.2f}-{max(w):.2f}, "
          f"n_eff = {sum(w) ** 2 / sum(x * x for x in w):.1f}; tiers {tiers}")
    if changed:
        print(f"WARNING: {len(changed)} tasks differ from v1 apart from the new fields: {changed}")
    else:
        print("every question and oracle row is identical to v1")


if __name__ == "__main__":
    main()
