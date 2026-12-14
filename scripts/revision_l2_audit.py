#!/usr/bin/env python3
"""Extract a manuscript-ready L2 failure decomposition from frozen Phase 1 tables."""
import argparse
import csv
import io
import json
import subprocess


def show(ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"]).decode()


def count(row, key):
    return int(round(float(row[key]) * int(row["n"])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="phase1-benchmark")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = list(csv.DictReader(io.StringIO(show(args.ref, "reports/phase1/l2_models.csv"))))
    fields = ["model", "n", "successes", "success_rate", "invalid", "cut_off", "valid_or_feasible", "intent_met", "harmed", "met_but_harmed", "robust_success", "gain", "gain_ci95"]
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({
                "model": r["model"], "n": r["n"],
                "successes": count(r, "success_or_accuracy"), "success_rate": r["success_or_accuracy"],
                "invalid": count(r, "invalid"), "cut_off": count(r, "cut_off"),
                "valid_or_feasible": int(r["n"]) - count(r, "invalid"),
                "intent_met": count(r, "met"), "harmed": count(r, "harmed"),
                "met_but_harmed": count(r, "met_but_harmed"), "robust_success": count(r, "robust"),
                "gain": r["gain"], "gain_ci95": r["gain_ci95"],
            })
    pub = json.loads(show(args.ref, "reports/phase1/l2_publication.json"))
    release = json.loads(show(args.ref, "reports/phase1/l2_release_validation.json"))
    with open(args.out + ".provenance.json", "w") as f:
        json.dump({"source_ref": args.ref, "dataset_sha256": pub["dataset_sha256"], "publication": pub["publication"], "release": release}, f, indent=2)
    print("models", len(rows), "dataset_sha256", pub["dataset_sha256"])


if __name__ == "__main__":
    main()
