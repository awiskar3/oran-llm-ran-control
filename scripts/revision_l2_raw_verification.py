#!/usr/bin/env python3
"""Verify the Phase 1 L2 inference artifacts against the scored summary.

This intentionally checks provenance and parser-level quantities only.  The
final success/intent/no-harm labels are produced by the simulator-scoring
pipeline and are therefore compared with the registered scored CSV, not
recomputed from model JSONL alone.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path


REF = "phase1-benchmark"
SUMMARY = "reports/phase1/l2_models.csv"
RAW = {
    "gemma2-2b-oransight": "results/phase1/gpu_imports/gpu-v4/ngl99/l2/gemma2-2b-oransight/gemma2-2b-oransight.jsonl",
    "gemma2-2b-tele": "results/phase1/gpu_imports/gpu-v4/ngl99/l2/gemma2-2b-tele/gemma2-2b-tele.jsonl",
    "gemma2-2b": "results/phase1/gpu_imports/gpu-v4/ngl99/l2/gemma2-2b/gemma2-2b.jsonl",
    "llama3-8b": "results/phase1/gpu_imports/gpu-v4/ngl18/l2/llama3-8b/llama3-8b.jsonl",
    "llama3.1-8b-oransight": "results/phase1/gpu_imports/gpu-v4/ngl18/l2/llama3.1-8b-oransight/llama3.1-8b-oransight.jsonl",
    "llama3.1-8b": "results/phase1/gpu_imports/gpu-v4/ngl18/l2/llama3.1-8b/llama3.1-8b.jsonl",
    "llama3.2-1b-tele": "results/phase1/gpu_imports/gpu-v4/ngl99/l2/llama3.2-1b-tele/llama3.2-1b-tele.jsonl",
    "llama3.2-1b": "results/phase1/gpu_imports/gpu-v4/ngl99/l2/llama3.2-1b/llama3.2-1b.jsonl",
    "phi3.5-mini": "results/phase1/gpu_imports/gpu-v4/ngl16/l2/phi3.5-mini/phi3.5-mini.jsonl",
    "qwen2.5-7b-oransight": "results/phase1/gpu_imports/gpu-v4/ngl18/l2/qwen2.5-7b-oransight/qwen2.5-7b-oransight.jsonl",
    "qwen2.5-7b": "results/phase1/gpu_imports/gpu-v4/ngl18/l2/qwen2.5-7b/qwen2.5-7b.jsonl",
    "tele-llama3-8b": "results/phase1/gpu_imports/gpu-v4/ngl18/l2/tele-llama3-8b/tele-llama3-8b.jsonl",
}
SCORED = {model: f"results/phase1/l2_v2/{model}.jsonl" for model in RAW}
SCORED["phi4-14b"] = "results/phase1/l2_v2/phi4-14b.jsonl"


def git_bytes(path: str) -> bytes:
    return subprocess.check_output(["git", "show", f"{REF}:{path}"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    summary = {}
    for row in csv.DictReader(git_bytes(SUMMARY).decode().splitlines()):
        summary[row["model"]] = row
    records = []
    for model, path in RAW.items():
        blob = git_bytes(path)
        rows = [json.loads(line) for line in blob.decode().splitlines() if line.strip()]
        ids = [r.get("id") for r in rows]
        parse_counts = {}
        for r in rows:
            parse_counts[str(r.get("parse"))] = parse_counts.get(str(r.get("parse")), 0) + 1
        valid = sum(bool(r.get("valid")) for r in rows)
        row = summary[model]
        records.append({
            "model": model,
            "raw_path": path,
            "raw_sha256": hashlib.sha256(blob).hexdigest(),
            "raw_n": len(rows),
            "unique_ids": len(set(ids)),
            "raw_valid": valid,
            "raw_invalid": len(rows) - valid,
            "parse_counts": json.dumps(parse_counts, sort_keys=True),
            "summary_n": row["n"],
            "summary_complete": row["complete"],
            "summary_success": row["success_or_accuracy"],
            "summary_invalid": row["invalid"],
            "summary_cut_off": row["cut_off"],
            "n_matches": str(len(rows) == int(row["n"])),
            "ids_unique": str(len(rows) == len(set(ids))),
            "valid_matches_summary_invalid": str((len(rows) - valid) == round(float(row["invalid"]) * int(row["n"]))),
        })
        scored_blob = git_bytes(SCORED[model])
        scored = [json.loads(line) for line in scored_blob.decode().splitlines() if line.strip()]
        scored_success = sum(bool(r.get("success")) for r in scored)
        scored_met = sum(bool(r.get("met")) for r in scored)
        scored_robust = sum(bool(r.get("robust")) for r in scored)
        scored_harmed = sum(bool(r.get("met")) and not bool(r.get("success")) for r in scored)
        records[-1].update({
            "scored_path": SCORED[model],
            "scored_sha256": hashlib.sha256(scored_blob).hexdigest(),
            "scored_n": len(scored),
            "scored_success": scored_success,
            "scored_met": scored_met,
            "scored_robust": scored_robust,
            "scored_met_but_harmed": scored_harmed,
            "scored_matches_summary": str(
                len(scored) == int(row["n"])
                and scored_success == round(float(row["success_or_accuracy"]) * int(row["n"]))
                and scored_met == round(float(row["met"]) * int(row["n"]))
                and scored_robust == round(float(row["robust"]) * int(row["n"]))
                and scored_harmed == round(float(row["met_but_harmed"]) * int(row["n"]))
            ),
        })
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    provenance = {
        "ref": REF,
        "summary": SUMMARY,
        "note": "Raw JSONL is the inference/parser artifact; final L2 success requires the separate simulator-scoring outputs.",
        "models": len(records),
    }
    args.out.with_suffix(args.out.suffix + ".provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(f"wrote {args.out} ({len(records)} models)")


if __name__ == "__main__":
    main()
