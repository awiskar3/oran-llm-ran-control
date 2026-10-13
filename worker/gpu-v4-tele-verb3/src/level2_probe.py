#!/usr/bin/env python3
"""Level-2 milestone M0: feasibility probe for knob control.

Takes a few degraded Level-1 scenarios and checks, by simulation only:
  1. environment fixity: changing knobs (same RngRun) leaves UE positions
     and offered traffic unchanged (cell association MAY change: UEs attach
     to the strongest cell, so power knobs move cell borders);
  2. run-to-run determinism: re-running the same config gives identical KPMs;
  3. knob sensitivity: one-at-a-time sweeps of every knob in sim.KNOBS;
  4. measurement stability: simTime 800 ms vs 1600 ms;
  5. timing: wall-clock seconds per simulation.
Output: reports/level2planning/m0_probe.jsonl (raw) and m0_probe.md (summary).
"""

import argparse
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oranllm import kpm, scenarios, sim  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(REPO, "reports", "level2planning")
DEGRADED = ["congestion", "coverage", "interference", "slice_imbalance"]
METRICS = ["urllc_thr_ratio", "urllc_delay", "urllc_loss",
           "embb_thr_ratio", "embb_delay", "embb_loss", "sinr", "mcs", "bler"]
BW_SPLITS = [(20e6, 100e6), (40e6, 80e6), (50e6, 50e6), (80e6, 40e6), (100e6, 20e6)]


def prbs(bw, mu):
    return bw / (12 * 15e3 * 2 ** mu)


def max_valid_mu(bw, mu):
    """Largest numerology <= mu that leaves the carrier more than 7 PRBs."""
    while mu > 0 and prbs(bw, mu) < 8:
        mu -= 1
    return mu


def variants(base):
    """One-at-a-time knob changes around a base scenario: (knob, value-label, params)."""
    out = []

    def add(knob, label, **changes):
        p = dict(base)
        p.update(changes)
        if p != base:
            out.append((knob, label, p))

    for pw in (20, 28, 36, 44):
        add("totalTxPower", f"{pw} dBm", totalTxPower=pw)
    n = base["gNbNum"]
    for off in (-6, -12):
        offs = ",".join([str(off)] + ["0"] * (n - 1))
        add("cellPowerOffsets", offs, cellPowerOffsets=offs)
    for b1, b2 in BW_SPLITS:
        add("bandwidth", f"{b1/1e6:.0f}/{b2/1e6:.0f} MHz", bandwidthBand1=b1, bandwidthBand2=b2,
            numerologyBwp1=max_valid_mu(b1, base["numerologyBwp1"]),
            numerologyBwp2=max_valid_mu(b2, base["numerologyBwp2"]))
    for mu in (0, 2, 4):
        if prbs(base["bandwidthBand1"], mu) >= 8:
            add("numerologyBwp1", f"mu={mu}", numerologyBwp1=mu)
        if prbs(base["bandwidthBand2"], mu) >= 8:
            add("numerologyBwp2", f"mu={mu}", numerologyBwp2=mu)
    for s in sim.KNOBS["scheduler"]["choices"]:
        add("scheduler", s, scheduler=s)
    return out


def env_signature(report):
    """What must NOT change when only knobs change."""
    # distance_m is to the *serving* gNB, which may change, so it is left out.
    return sorted((u["imsi"], u["traffic"], round(u.get("offered_mbps") or 0, 3))
                  for u in report["ues"])


def cells(report):
    return {u["imsi"]: u["cell_id"] for u in report["ues"]}


def pick_bases(per_class):
    rows = [json.loads(line) for line in open(os.path.join(REPO, "data", "level1", "scenarios.jsonl"))]
    bases = []
    for label in DEGRADED:
        rs = [r for r in rows if r["label"] == label]
        # one 2-cell and one 3-cell scenario per class
        for ncell in (2, 3)[:per_class]:
            r = next(r for r in rs if r["scenario"]["gNbNum"] == ncell)
            bases.append((r["id"], label, scenarios.sim_params(r["scenario"])))
    return bases


def fmt(v, nd=2):
    return "NA" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.{nd}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=2, choices=[1, 2])
    ap.add_argument("--workers", type=int, default=None)
    args = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)

    bases = pick_bases(args.per_class)
    jobs = []  # (base_id, label, kind, knob, value, params)
    for bid, label, p in bases:
        jobs.append((bid, label, "base", "-", "as-is", p))
        jobs.append((bid, label, "long", "simTime", "1600ms", {**p, "simTime": "1600ms"}))
        for knob, val, q in variants(p):
            jobs.append((bid, label, "sweep", knob, val, q))
    print(f"{len(bases)} base scenarios, {len(jobs)} simulations (plus {len(bases)} uncached reruns)")

    t0 = time.time()
    done = [0]

    def progress(i, r):
        done[0] += 1
        if done[0] % 10 == 0 or done[0] == len(jobs):
            print(f"  {done[0]}/{len(jobs)}  {time.time() - t0:.0f}s", flush=True)

    results = sim.run_many([j[5] for j in jobs], workers=args.workers, on_done=progress)

    # determinism: rerun each base without the cache
    reruns = {}
    for bid, _, p in bases:
        try:
            reruns[bid] = sim.run(p, use_cache=False)
        except Exception as e:
            reruns[bid] = {"error": str(e)}

    rows = []
    base_sig, base_sum, base_cells = {}, {}, {}
    for j, r in zip(jobs, results):
        if j[2] == "base" and "error" not in r:
            base_sig[j[0]] = env_signature(r)
            base_sum[j[0]] = kpm.summary(r)
            base_cells[j[0]] = cells(r)
    for (bid, label, kind, knob, val, p), r in zip(jobs, results):
        row = {"base": bid, "label": label, "kind": kind, "knob": knob, "value": val,
               "params": p, "duration_sec": r.get("duration_sec")}
        if "error" in r:
            row["error"] = r["error"][:300]
        else:
            row["summary"] = kpm.summary(r)
            if kind == "sweep":
                row["env_same"] = env_signature(r) == base_sig.get(bid)
                bc = base_cells.get(bid, {})
                row["ues_moved"] = sum(bc.get(i) != c for i, c in cells(r).items())
        rows.append(row)
    with open(os.path.join(OUT_DIR, "m0_probe.jsonl"), "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")

    write_report(bases, rows, results, reruns, base_sum)


def write_report(bases, rows, results, reruns, base_sum):
    L = ["# Level 2 M0: feasibility probe", "",
         "Generated by `src/level2_probe.py`. Raw rows: `m0_probe.jsonl`.", ""]
    ok = [r for r in rows if "error" not in r]
    errs = [r for r in rows if "error" in r]

    # 1. environment fixity
    sweeps = [r for r in ok if r["kind"] == "sweep"]
    bad = [r for r in sweeps if not r["env_same"]]
    L += ["## 1. Environment fixity", "",
          f"{len(sweeps) - len(bad)}/{len(sweeps)} knob variants keep UE positions, "
          "and offered load identical to their base (distance to the serving gNB and cell "
          "association are allowed to change).", ""]
    for r in bad:
        L.append(f"- CHANGED: {r['base']} {r['knob']}={r['value']}")
    L.append("")

    # 2. determinism
    L += ["## 2. Run-to-run determinism", ""]
    base_reports = {j["base"]: res for j, res in zip(rows, results) if j["kind"] == "base"}
    for bid, _, _ in bases:
        a, b = base_reports.get(bid, {}), reruns.get(bid, {})
        same = "error" not in a and "error" not in b and a.get("ues") == b.get("ues")
        L.append(f"- {bid}: {'identical' if same else 'DIFFERENT'}")
    L.append("")

    # 3. sensitivity: largest change of each metric per knob, across all bases
    L += ["## 3. Knob sensitivity (one-at-a-time)", "",
          "Largest absolute change from the base value, over all variants and bases. "
          "thr_ratio = delivered/offered (0–1), delay in ms, loss in %, SINR in dB.", "",
          "| Knob | " + " | ".join(METRICS) + " |",
          "|---|" + "---|" * len(METRICS)]
    knobs = []
    for r in sweeps:
        if r["knob"] not in knobs:
            knobs.append(r["knob"])
    for knob in knobs:
        cells = []
        for m in METRICS:
            d = [abs(r["summary"][m] - base_sum[r["base"]][m]) for r in sweeps
                 if r["knob"] == knob and r["base"] in base_sum
                 and not math.isnan(r["summary"].get(m, math.nan))
                 and not math.isnan(base_sum[r["base"]].get(m, math.nan))]
            cells.append(fmt(max(d)) if d else "NA")
        L.append(f"| {knob} | " + " | ".join(cells) + " |")
    L.append("")

    L += ["### Per-scenario detail", ""]
    short = ["urllc_thr_ratio", "urllc_delay", "embb_thr_ratio", "embb_delay", "sinr"]
    for bid, label, _ in bases:
        L += [f"**{bid}** ({label})", "",
              "| Variant | " + " | ".join(short) + " | env same | UEs moved cell | sec |",
              "|---|" + "---|" * (len(short) + 3)]
        for r in rows:
            if r["base"] != bid:
                continue
            name = "base" if r["kind"] == "base" else f"{r['knob']}={r['value']}"
            if "error" in r:
                L.append(f"| {name} | error: {r['error'][:60]} |")
                continue
            s = r["summary"]
            L.append(f"| {name} | " + " | ".join(fmt(s.get(m, math.nan)) for m in short)
                     + f" | {r.get('env_same', '-')} | {r.get('ues_moved', '-')}"
                     + f" | {fmt(r['duration_sec'], 0)} |")
        L.append("")

    # 4. measurement stability
    L += ["## 4. Measurement window: 800 ms vs 1600 ms", "",
          "| Scenario | " + " | ".join(short) + " |", "|---|" + "---|" * len(short)]
    for bid, _, _ in bases:
        lo = next((r for r in ok if r["base"] == bid and r["kind"] == "base"), None)
        hi = next((r for r in ok if r["base"] == bid and r["kind"] == "long"), None)
        if lo and hi:
            L.append(f"| {bid} | " + " | ".join(
                f"{fmt(lo['summary'].get(m, math.nan))} → {fmt(hi['summary'].get(m, math.nan))}"
                for m in short) + " |")
    L.append("")

    # 5. timing
    secs = sorted(r["duration_sec"] for r in ok if r["duration_sec"] and r["kind"] != "long")
    L += ["## 5. Timing", ""]
    if secs:
        L += [f"- {len(secs)} simulations at 800 ms (cached ones report their original time): "
              f"median {secs[len(secs)//2]:.0f} s, p90 {secs[int(0.9*len(secs))]:.0f} s, "
              f"max {secs[-1]:.0f} s, run concurrently."]
    L += [f"- Errors: {len(errs)}"] + [f"  - {r['base']} {r['knob']}={r['value']}: {r['error'][:150]}"
                                         for r in errs]
    L.append("")
    with open(os.path.join(OUT_DIR, "m0_probe.md"), "w") as f:
        f.write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
