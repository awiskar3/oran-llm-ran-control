#!/usr/bin/env python3
"""
run_experiments.py

Reads config/presets.yaml, runs the ns-3 scenario once per preset (x repeats),
and stores everything produced by that run under:

    data/<label>/<run_id>/
        params.json      - the exact params + metadata for this run
        stdout.log        - full console output from ns-3
        stderr.log
        <any output files matched by output_files glob patterns>

This keeps "which settings -> which network state" (the label) attached to
every run's raw data, so you can later build a dataset like:

    label, param1, param2, ..., kpi1, kpi2, ...

Usage:
    python3 run_experiments.py --config config/presets.yaml --ns3-dir ~/projects/ns-3-dev
    python3 run_experiments.py --only good_signal,cell_edge   # run a subset
"""

import argparse
import datetime
import glob
import json
import multiprocessing as mp
import os
import queue
import shutil
import subprocess
import sys
import time

try:
    import yaml
except ImportError:
    sys.exit("Missing dependency. Install it with: pip3 install pyyaml")


def build_command(example: str, params: dict) -> str:
    """Build the ns3 run argument string, e.g. 'cttc-nr-demo --numUes=4 ...'"""
    parts = [example]
    for key, value in params.items():
        parts.append(f"--{key}={value}")
    return " ".join(parts)


def collect_new_files(ns3_dir: str, patterns, since_ts: float):
    """Return files under ns3_dir matching any glob pattern, modified after since_ts."""
    found = []
    for pattern in patterns:
        for path in glob.glob(os.path.join(ns3_dir, pattern)):
            if os.path.isfile(path) and os.path.getmtime(path) >= since_ts:
                found.append(path)
    return found


def run_once(ns3_dir, example, label, description, params, run_index,
             output_files_patterns, dry_run=False, worker_id=None):
    timestamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    run_id = f"{timestamp}_run{run_index}"
    out_dir = os.path.join("data", label, run_id)
    os.makedirs(out_dir, exist_ok=True)
    run_params = dict(params)
    run_params["RngRun"] = run_index
    # cttc-nr-demo (and similar ns-3 examples) write their per-flow KPI
    # stats to outputDir/simTag; point that straight at this run's folder
    # so the data lands in data/<label>/<run_id>/ instead of ns3_dir.
    run_params.setdefault("outputDir", os.path.abspath(out_dir))
    run_params.setdefault("simTag", "kpis")
    cmd_str = build_command(example, run_params)
    full_cmd = ["./ns3", "run", cmd_str]

    tag = f"worker {worker_id}" if worker_id is not None else "main"
    print(f"\n=== [{tag}] [{label}] run {run_index} ===")
    print(f"    {cmd_str}")

    metadata = {
        "label": label,
        "description": description,
        "example": example,
        "params": run_params,
        "rng_run": run_index,
        "run_index": run_index,
        "timestamp": timestamp,
        "command": cmd_str,
    }

    if dry_run:
        metadata["dry_run"] = True
        with open(os.path.join(out_dir, "params.json"), "w") as f:
            json.dump(metadata, f, indent=2)
        return

    start_ts = time.time()
    result = subprocess.run(
        full_cmd,
        cwd=ns3_dir,
        capture_output=True,
        text=True,
    )

    with open(os.path.join(out_dir, "stdout.log"), "w") as f:
        f.write(result.stdout)
    with open(os.path.join(out_dir, "stderr.log"), "w") as f:
        f.write(result.stderr)

    metadata["returncode"] = result.returncode
    metadata["duration_sec"] = round(time.time() - start_ts, 2)

    # Sweep up any output files (FlowMonitor XML, pcaps, CSVs, etc.) the
    # scenario wrote into the ns-3 root during this run, and move them in.
    if output_files_patterns:
        for path in collect_new_files(ns3_dir, output_files_patterns, start_ts):
            dest = os.path.join(out_dir, os.path.basename(path))
            shutil.move(path, dest)
            metadata.setdefault("collected_files", []).append(os.path.basename(dest))

    with open(os.path.join(out_dir, "params.json"), "w") as f:
        json.dump(metadata, f, indent=2)

    status = "OK" if result.returncode == 0 else f"FAILED (code {result.returncode})"
    print(f"    -> {status}, {metadata['duration_sec']}s, saved to {out_dir}")


def consume(worker_id, job_queue, ns3_dir, output_patterns, dry_run):
    """Pull jobs off the queue until it's empty, then exit."""
    while True:
        try:
            example, label, description, params, run_index = job_queue.get_nowait()
        except queue.Empty:
            print(f"[worker {worker_id}] queue empty, terminating")
            return
        run_once(ns3_dir, example, label, description, params, run_index,
                  output_patterns, dry_run=dry_run, worker_id=worker_id)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="src/presets.yaml")
    parser.add_argument("--ns3-dir", default=os.path.expanduser("~/projects/ns-3-dev"))
    parser.add_argument("--only", default=None,
                         help="Comma-separated list of preset labels to run (default: all)")
    parser.add_argument("--output-files", default="*.xml",
                         help="Comma-separated glob patterns (relative to ns-3 dir) to collect "
                              "after each run, e.g. '*.xml,*.pcap'")
    parser.add_argument("--dry-run", action="store_true",
                         help="Print what would run without invoking ns-3")
    parser.add_argument("--workers", type=int, default=4,
                         help="Number of concurrent worker processes")
    args = parser.parse_args()

    with open(args.config) as f:
        config = yaml.safe_load(f)

    example = config["example"]
    repeats = config.get("repeats", 1)
    presets = config["presets"]
    output_patterns = [p.strip() for p in args.output_files.split(",") if p.strip()]

    only = set(args.only.split(",")) if args.only else None

    if not os.path.isdir(args.ns3_dir):
        sys.exit(f"ns-3 directory not found: {args.ns3_dir}")

    # Producer: fill the queue completely before any worker starts.
    job_queue = mp.Queue()
    job_count = 0
    for label, spec in presets.items():
        if only and label not in only:
            continue
        description = spec.get("description", "")
        params = spec.get("params", {})
        for i in range(1, repeats + 1):
            job_queue.put((example, label, description, params, i))
            job_count += 1

    if job_count == 0:
        sys.exit("No matching presets to run (check --only against config presets)")

    print(f"Queued {job_count} run(s) across {args.workers} worker(s)")

    # Consumers: each pulls from the queue until it's empty, then terminates.
    workers = [
        mp.Process(target=consume, args=(wid, job_queue, args.ns3_dir, output_patterns, args.dry_run))
        for wid in range(args.workers)
    ]
    for p in workers:
        p.start()
    for p in workers:
        p.join()

    print("\nAll runs complete. Results are under ./data/<label>/<run_id>/")


if __name__ == "__main__":
    main()
