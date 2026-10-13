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
from oranllm.provenance import digest, file_hash, revision
from oranllm import intents, kpm, scenarios_legacy as scenarios, sim  # noqa: E402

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


def choose_intent(task_id, env_type, starved, noop_report, cand, probes, counts=None):
    """Pick an intent the no-op robustly fails and some candidate robustly meets
    without harm, or None."""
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
    if not options:
        return None
    rng = random.Random(f"{task_id}-intent")
    eligible = sorted(options)
    if counts is not None:
        minimum = min(counts.get((env_type, f), 0) for f in eligible)
        eligible = [f for f in eligible if counts.get((env_type, f), 0) == minimum]
    fam = rng.choice(eligible)
    return intents.make(fam, rng.choice(options[fam]))


def build_task(task_id, env_type, seed, starved, env, base, noop, cand_knobs, cand_reports, probes, counts=None):
    cand = [{"knobs": k, "report": None if "error" in r else r} for k, r in zip(cand_knobs, cand_reports)]
    probes = [p for p in probes if "error" not in p]
    if len(probes) < len(intents.NOISE_SHIFTS_MS):
        return None
    it = choose_intent(task_id, env_type, starved, noop, cand, probes, counts)
    if it is None:
        return None
    margin = intents.noise(it["family"], noop, probes)
    v_noop = intents.value(it, noop)
    better_low = intents.FAMILIES[it["family"]]["better"] == "lower"
    rows = []
    for c in cand:
        if c["report"] is None:
            rows.append({"knobs": c["knobs"], "error": True})
            continue
        v = intents.value(it, c["report"])
        harm = intents.harm(it, c["report"], noop)
        rows.append({"knobs": c["knobs"], "value": v, "meets": intents.meets(it, v), "harm": harm,
                     "success": intents.meets(it, v) and not harm,
                     "robust": intents.robust_meets(it, c["report"], margin) and not harm,
                     "summary": kpm.summary(c["report"])})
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
                  "probe_values": [intents.value(it, p) for p in probes]},
        "oracle": {"n_configs": len(rows), "n_errors": len(rows) - len(ok),
                   "n_meet": len(meeting), "frac_meet": len(meeting) / len(rows),
                   "n_robust": sum(r["robust"] for r in ok),
                   "best_value": best["value"], "best_knobs": best["knobs"],
                   "minimal_knobs": minimal["knobs"],
                   "minimal_n_changed": n_changed(minimal["knobs"], base)},
        "candidates": rows,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-env", type=int, default=15)
    ap.add_argument("--n-random", type=int, default=30)
    ap.add_argument("--max-seed", type=int, default=80)
    ap.add_argument("--batch", type=int, default=4, help="environments simulated together")
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--envs", default=",".join(ENV_TYPES))
    ap.add_argument("--out", default="data/level2/tasks.jsonl")
    ap.add_argument("--phase1", action="store_true", help="content-bound v2 generation and complete oracle checks")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    if args.phase1:
        identity = dict(per_env=args.per_env, n_random=args.n_random, max_seed=args.max_seed,
                        envs=args.envs, simulator=file_hash(sim.binary()),
                        sources={p: file_hash(p) for p in [__file__, "src/oranllm/intents.py", "src/oranllm/scenarios_legacy.py"]})
        meta_path = args.out + ".generation.json"
        record = dict(identity=identity, git_commit=revision())
        if os.path.exists(meta_path):
            record = json.load(open(meta_path))
            if record["identity"] != identity:
                raise ValueError("generation identity mismatch")
        elif os.path.exists(args.out):
            raise ValueError("unidentified generation")
        with open(meta_path, "w") as f:
            json.dump(record, f, indent=2)
    done_ids, have, counts = set(), {}, {}
    if os.path.exists(args.out):
        for line in open(args.out):
            t = json.loads(line)
            done_ids.add(t["id"])
            stratum = (t["env_type"], t["intent"]["family"])
            counts[stratum] = counts.get(stratum, 0) + 1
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
                tid = f"v2-{env_type}-{seed}" if args.phase1 else f"{env_type}-{seed}"
                if tid not in done_ids:
                    run_seed = (ENV_TYPES.index(env_type) + 1) * 1000000 + seed if args.phase1 else seed
                    params = scenarios.sample(env_type, run_seed)
                    if args.phase1:
                        params['ns3::NrUeRrc::BwpSwitchHysteresis'] = 1000
                    batch.append((tid, run_seed, params))
                seed += 1
            if not batch:
                break
            envs = []
            for tid, s, p in batch:
                env, knobs = split(p)
                envs.append((tid, s, p.get("_starved_slice"), env, knobs))
            noops = sim.run_many([{**e[3], **e[4]} for e in envs], workers=args.workers)

            if args.phase1 and any("error" in r for r in noops):
                raise RuntimeError("transient no-op failure; rerun safely")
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
            if args.phase1 and any("error" in r for r in reports):
                raise RuntimeError("incomplete oracle/noise simulations; rerun safely")
            n_sh = len(intents.NOISE_SHIFTS_MS)
            probe_reps = [reports[n_oracle + i * n_sh:n_oracle + (i + 1) * n_sh] for i in range(len(live))]

            # 3. choose intents and write tasks
            pos = 0
            for ((tid, s, starved, env, knobs), noop), cands, probes in zip(live, jobs, probe_reps):
                reps = reports[pos:pos + len(cands)]
                pos += len(cands)
                if have.get(env_type, 0) >= args.per_env:
                    break
                task = build_task(tid, env_type, s, starved, env, knobs, noop, cands, reps, probes, counts if args.phase1 else None)
                if task is None:
                    reject(rejected_path, tid, "no feasible intent")
                    continue
                if args.phase1:
                    task["generation"] = {"version": "phase1-l2-v2", "intent_selection": "least represented feasible family"}
                    stratum = (env_type, task["intent"]["family"])
                    counts[stratum] = counts.get(stratum, 0) + 1
                with open(args.out, "a") as f:
                    f.write(json.dumps(task) + "\n")
                have[env_type] = have.get(env_type, 0) + 1
                o = task["oracle"]
                print(f"  {tid}: {task['intent']['text']}  no-op={task['noop']['value']:.3g} "
                      f"best={o['best_value']:.3g}  margin={task['noise']['margin']:.3g}  "
                      f"meet {o['n_meet']}/{o['n_configs']}", flush=True)
        print(f"{env_type}: {have.get(env_type, 0)} tasks", flush=True)
    if args.phase1:
        missing = {e: args.per_env - have.get(e, 0) for e in args.envs.split(",") if have.get(e, 0) < args.per_env}
        rows = [json.loads(s) for s in open(args.out)] if os.path.exists(args.out) else []
        with open(args.out + ".validation.json", "w") as f:
            json.dump(dict(n=len(rows), sha256=digest(rows), missing=missing, complete=not missing), f, indent=2)
        if missing:
            raise RuntimeError(f"incomplete L2 quotas: {missing}")
    print(f"done in {time.time() - t0:.0f}s: {have}")


def reject(path, tid, why):
    print(f"  {tid}: rejected ({why})", flush=True)
    with open(path, "a") as f:
        f.write(tid + "\n")


if __name__ == "__main__":
    main()
