#!/usr/bin/env python3
"""Generate the Level-2 (decision making) benchmark, v1.

For each degraded environment type (the L1 root-cause samplers):
  1. sample an environment and simulate it with its current knobs (the no-op);
  2. run the oracle: a one-knob-at-a-time sweep plus --n-random random
     multi-knob changes, all within the valid knob space;
  3. measure the noise band: re-run the unchanged network with the traffic start
     shifted by a few ms (intents.NOISE_SHIFTS_MS);
  4. pick one single-constraint intent (family + threshold level from
     oranllm.intents) that the no-op fails by more than the noise band, and that
     at least one oracle config meets by more than the noise band without
     harming the other slice (intents.harm).
Environments where no such intent exists are rejected.

Output: data/level2/tasks.jsonl, appended one task at a time (the run resumes;
simulations are cached in data/sim_cache/).
"""

import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oranllm import intents, kpm, scenarios, sim  # noqa: E402

ENV_TYPES = ["congestion", "coverage", "interference", "slice_imbalance"]
BW = sim.KNOBS["bandwidthBand1"]["choices"]
BW_PAIRS = [(a, b) for a in BW for b in BW if a + b <= sim.MAX_TOTAL_BANDWIDTH]
POWER_LEVELS = [20, 24, 28, 32, 36, 40, 44, 46]
SWEEP_POWER = [20, 28, 36, 44]
SWEEP_BW = [(20e6, 100e6), (40e6, 80e6), (50e6, 50e6), (80e6, 40e6), (100e6, 20e6)]
OFFSET_LEVELS = [0, -3, -6, -12]
NUMEROLOGIES = sim.KNOBS["numerologyBwp1"]["choices"]
SCHEDULERS = sim.KNOBS["scheduler"]["choices"]


def split(p):
    """Scenario params -> (environment, knobs). Offsets are put in canonical form."""
    p = scenarios.sim_params(p)
    knobs = {k: p[k] for k in sim.KNOBS}
    knobs["cellPowerOffsets"] = sim.format_offsets(
        sim.parse_offsets(knobs["cellPowerOffsets"], p["gNbNum"]))
    env = {k: v for k, v in p.items() if k not in sim.KNOBS}
    return env, knobs


def valid_mus(bw):
    return [m for m in NUMEROLOGIES if sim.prbs(bw, m) >= sim.MIN_PRBS]


def clamp_mu(k):
    """After a bandwidth change, lower each numerology until the carrier has enough PRBs."""
    for b in ("1", "2"):
        mus = valid_mus(k["bandwidthBand" + b])
        mu = k["numerologyBwp" + b]
        if mu not in mus:
            k["numerologyBwp" + b] = max(m for m in mus if m <= mu) if any(m <= mu for m in mus) else mus[0]
    return k


def sweep(base, n_cells):
    """One-knob-at-a-time variants of the base knobs."""
    out = []

    def add(**ch):
        out.append(clamp_mu({**base, **ch}))

    for pw in SWEEP_POWER:
        add(totalTxPower=pw)
    for c in range(n_cells):
        for off in (-6, -12):
            vals = [0.0] * n_cells
            vals[c] = off
            add(cellPowerOffsets=sim.format_offsets(vals))
    for b1, b2 in SWEEP_BW:
        add(bandwidthBand1=b1, bandwidthBand2=b2)
    for b in ("1", "2"):
        for mu in valid_mus(base["bandwidthBand" + b]):
            add(**{"numerologyBwp" + b: mu})
    for s in SCHEDULERS:
        add(scheduler=s)
    return out


def random_change(base, n_cells, rng):
    """Change 2 or 3 randomly chosen knob groups at once."""
    k = dict(base)
    groups = rng.sample(["power", "offsets", "bandwidth", "mu1", "mu2", "scheduler"], rng.choice([2, 3]))
    if "bandwidth" in groups:
        k["bandwidthBand1"], k["bandwidthBand2"] = rng.choice(BW_PAIRS)
        clamp_mu(k)
    if "power" in groups:
        k["totalTxPower"] = rng.choice(POWER_LEVELS)
    if "offsets" in groups:
        k["cellPowerOffsets"] = sim.format_offsets([float(rng.choice(OFFSET_LEVELS)) for _ in range(n_cells)])
    for b in ("1", "2"):
        if "mu" + b in groups:
            k["numerologyBwp" + b] = rng.choice(valid_mus(k["bandwidthBand" + b]))
    if "scheduler" in groups:
        k["scheduler"] = rng.choice(SCHEDULERS)
    return k


def oracle_candidates(task_id, base, n_cells, n_random):
    seen, out = {json.dumps(base, sort_keys=True)}, []

    def push(k):
        key = json.dumps(k, sort_keys=True)
        if key not in seen and not sim.validate_knobs(k, n_cells):
            seen.add(key)
            out.append(k)

    for k in sweep(base, n_cells):
        push(k)
    target = len(out) + n_random
    rng = random.Random(f"{task_id}-oracle")
    tries = 0
    while len(out) < target and tries < 50 * n_random:
        tries += 1
        push(random_change(base, n_cells, rng))
    return out


def n_changed(a, b):
    return sum(a[k] != b[k] for k in sim.KNOBS)


def shift_start(env, ms):
    t = int(str(env["appStartTime"]).removesuffix("ms"))
    return {**env, "appStartTime": f"{t + ms}ms"}


def goal_pool(env_type, starved, noop_report, cand, probes):
    """Every intent the no-op robustly fails and some candidate robustly meets
    without harm, as {family: [threshold, ...]} (empty if there is none)."""
    options = {}
    for fam in intents.families_for(env_type, starved):
        m = intents.noise(fam, noop_report, probes)
        for x in intents.FAMILIES[fam]["levels"]:
            it = intents.make(fam, x)
            if not intents.robust_fails(it, noop_report, m) or any(
                    intents.meets(it, intents.value(it, p)) for p in probes):
                continue
            if any(c["report"] and intents.robust_meets(it, c["report"], m)
                   and not intents.harm(it, c["report"], noop_report) for c in cand):
                options.setdefault(fam, []).append(x)
    return options


def choose_intent(task_id, options):
    """Seeded pick from a goal pool: a family, then one of its thresholds (None if empty)."""
    if not options:
        return None
    rng = random.Random(f"{task_id}-intent")
    fam = rng.choice(sorted(options))
    return intents.make(fam, rng.choice(options[fam]))


def goal_rows(it, cand, noop, margin):
    """Per-candidate outcome of one intent (rows without knobs and summary)."""
    rows = []
    for c in cand:
        if c["report"] is None:
            rows.append({"error": True})
            continue
        v = intents.value(it, c["report"])
        harm = intents.harm(it, c["report"], noop)
        rows.append({"value": v, "meets": intents.meets(it, v), "harm": harm,
                     "success": intents.meets(it, v) and not harm,
                     "robust": intents.robust_meets(it, c["report"], margin) and not harm})
    return rows


def assemble_task(task_id, env_type, seed, starved, env, base, noop, it, margin, probe_values, rows):
    """A task record from one intent's candidate rows (each with knobs and, unless
    it errored, summary)."""
    v_noop = intents.value(it, noop)
    better_low = intents.FAMILIES[it["family"]]["better"] == "lower"
    ok = [r for r in rows if not r.get("error")]
    best = (min if better_low else max)(ok, key=lambda r: r["value"])
    meeting = [r for r in ok if r["success"]]
    minimal = min((r for r in ok if r["robust"]), key=lambda r: (n_changed(r["knobs"], base),
                                          r["value"] if better_low else -r["value"]))
    return {
        "id": task_id, "env_type": env_type, "seed": seed, "starved_slice": starved,
        "env": env, "knobs": base,
        "intent": {**it, "text": intents.text(it)},
        "noop": {"value": v_noop, "summary": kpm.summary(noop), "report": noop},
        "noise": {"margin": margin, "shifts_ms": intents.NOISE_SHIFTS_MS,
                  "probe_values": probe_values},
        "oracle": {"n_configs": len(rows), "n_errors": len(rows) - len(ok),
                   "n_meet": len(meeting), "frac_meet": len(meeting) / len(rows),
                   "n_robust": sum(r["robust"] for r in ok),
                   "best_value": best["value"], "best_knobs": best["knobs"],
                   "minimal_knobs": minimal["knobs"],
                   "minimal_n_changed": n_changed(minimal["knobs"], base)},
        "candidates": rows,
    }


def candidates(cand_knobs, cand_reports):
    return [{"knobs": k, "report": None if "error" in r else r} for k, r in zip(cand_knobs, cand_reports)]


def build_task(task_id, env_type, seed, starved, env, base, noop, cand_knobs, cand_reports, probes):
    cand = candidates(cand_knobs, cand_reports)
    probes = [p for p in probes if "error" not in p]
    if len(probes) < len(intents.NOISE_SHIFTS_MS):
        return None
    it = choose_intent(task_id, goal_pool(env_type, starved, noop, cand, probes))
    if it is None:
        return None
    margin = intents.noise(it["family"], noop, probes)
    rows = [{"knobs": c["knobs"], **r, **({} if r.get("error") else {"summary": kpm.summary(c["report"])})}
            for c, r in zip(cand, goal_rows(it, cand, noop, margin))]
    return assemble_task(task_id, env_type, seed, starved, env, base, noop, it, margin,
                         [intents.value(it, p) for p in probes], rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-env", type=int, default=15)
    ap.add_argument("--n-random", type=int, default=30)
    ap.add_argument("--max-seed", type=int, default=80)
    ap.add_argument("--batch", type=int, default=4, help="environments simulated together")
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--envs", default=",".join(ENV_TYPES))
    ap.add_argument("--out", default="data/level2/tasks.jsonl")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    done_ids, have = set(), {}
    if os.path.exists(args.out):
        for line in open(args.out):
            t = json.loads(line)
            done_ids.add(t["id"])
            have[t["env_type"]] = have.get(t["env_type"], 0) + 1
    rejected_path = args.out + ".rejected"
    if os.path.exists(rejected_path):
        done_ids.update(line.strip() for line in open(rejected_path))

    t0 = time.time()
    for env_type in args.envs.split(","):
        seed = 1
        while have.get(env_type, 0) < args.per_env and seed <= args.max_seed:
            # 1. no-op simulations for a batch of new environments
            batch = []
            while len(batch) < args.batch and seed <= args.max_seed:
                tid = f"{env_type}-{seed}"
                if tid not in done_ids:
                    batch.append((tid, seed, scenarios.sample(env_type, seed)))
                seed += 1
            if not batch:
                break
            envs = []
            for tid, s, p in batch:
                env, knobs = split(p)
                envs.append((tid, s, p.get("_starved_slice"), env, knobs))
            noops = sim.run_many([{**e[3], **e[4]} for e in envs], workers=args.workers)

            # drop environments that already meet every intent level they could get
            live = []
            for e, r in zip(envs, noops):
                tid, _, starved, _, _ = e
                fails = "error" not in r and any(
                    not intents.meets(intents.make(f, x), intents.value(intents.make(f, x), r))
                    for f in intents.families_for(env_type, starved) for x in intents.FAMILIES[f]["levels"])
                if fails:
                    live.append((e, r))
                else:
                    reject(rejected_path, tid, "no-op error" if "error" in r else "already healthy")

            # 2. noise probes and oracle for the surviving environments, in one parallel batch
            jobs = []
            for (tid, _, _, env, knobs), _ in live:
                cands = oracle_candidates(tid, knobs, env["gNbNum"], args.n_random)
                jobs.append(cands)
            flat = [{**live[i][0][3], **k} for i, cands in enumerate(jobs) for k in cands]
            n_oracle = len(flat)
            flat += [{**shift_start(env, ms), **knobs} for (_, _, _, env, knobs), _ in live
                     for ms in intents.NOISE_SHIFTS_MS]
            print(f"[{time.time() - t0:.0f}s] {env_type}: {len(live)}/{len(batch)} envs degraded, "
                  f"{n_oracle} oracle + {len(flat) - n_oracle} noise sims", flush=True)
            reports = sim.run_many(flat, workers=args.workers)
            n_sh = len(intents.NOISE_SHIFTS_MS)
            probe_reps = [reports[n_oracle + i * n_sh:n_oracle + (i + 1) * n_sh] for i in range(len(live))]

            # 3. choose intents and write tasks
            pos = 0
            for ((tid, s, starved, env, knobs), noop), cands, probes in zip(live, jobs, probe_reps):
                reps = reports[pos:pos + len(cands)]
                pos += len(cands)
                if have.get(env_type, 0) >= args.per_env:
                    break
                task = build_task(tid, env_type, s, starved, env, knobs, noop, cands, reps, probes)
                if task is None:
                    reject(rejected_path, tid, "no feasible intent")
                    continue
                with open(args.out, "a") as f:
                    f.write(json.dumps(task) + "\n")
                have[env_type] = have.get(env_type, 0) + 1
                o = task["oracle"]
                print(f"  {tid}: {task['intent']['text']}  no-op={task['noop']['value']:.3g} "
                      f"best={o['best_value']:.3g}  margin={task['noise']['margin']:.3g}  "
                      f"meet {o['n_meet']}/{o['n_configs']}", flush=True)
        print(f"{env_type}: {have.get(env_type, 0)} tasks", flush=True)
    print(f"done in {time.time() - t0:.0f}s: {have}")


def reject(path, tid, why):
    print(f"  {tid}: rejected ({why})", flush=True)
    with open(path, "a") as f:
        f.write(tid + "\n")


if __name__ == "__main__":
    main()
