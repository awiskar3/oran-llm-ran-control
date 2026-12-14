#!/usr/bin/env python3
"""Exact sklearn-style L1 validation audit using the frozen Phase 1 data.

The ordinary protocol mirrors src/level1_eval.py.  The grouped protocols use
the same depth-four tree and feature preprocessing, but replace the split
with deterministic group folds.  Group labels are design-condition labels
available in the dataset; they are not claimed to be independent simulator
seeds.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path

import pandas as pd
from sklearn.metrics import balanced_accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_val_predict
from sklearn.tree import DecisionTreeClassifier

FEATURES = [
    "n_cells", "rsrp", "sinr", "mcs", "bler", "nbr_gap",
    "urllc_thr_ratio", "urllc_loss", "urllc_delay",
    "embb_thr_ratio", "embb_loss", "embb_delay",
]
LABELS = ["normal", "congestion", "coverage", "interference", "slice_imbalance"]


def rows_from_git(ref: str):
    raw = subprocess.check_output(["git", "show", f"{ref}:data/phase1/l1_v2.jsonl"])
    return [json.loads(line) for line in raw.decode().splitlines() if line.strip()]


def score(y, pred):
    report = classification_report(y, pred, labels=LABELS, output_dict=True, zero_division=0)
    return {
        "accuracy": float(report["accuracy"]),
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
        "macro_precision": float(report["macro avg"]["precision"]),
        "macro_recall": float(report["macro avg"]["recall"]),
        "macro_f1": float(f1_score(y, pred, labels=LABELS, average="macro", zero_division=0)),
        "per_class": {lab: {k: float(report[lab][k]) for k in ("precision", "recall", "f1-score", "support")} for lab in LABELS},
        "confusion_matrix": confusion_matrix(y, pred, labels=LABELS).tolist(),
    }


def balanced_group_folds(groups, n_splits=5):
    """Deterministic GroupKFold assignment; groups remain intact."""
    return GroupKFold(n_splits=n_splits).split(range(len(groups)), groups=groups)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="phase1-benchmark")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    rows = rows_from_git(args.ref)
    X = pd.DataFrame([r["summary"] for r in rows]).reindex(columns=FEATURES)
    X = X.fillna({"nbr_gap": 99}).fillna(-1)
    y = [r["label"] for r in rows]
    design = ["|".join(map(str, r["stratum"][1:])) for r in rows]
    design_rep = [g + "|rep=" + r["id"].rsplit("-", 1)[-1] for g, r in zip(design, rows)]
    estimator = DecisionTreeClassifier(max_depth=4, random_state=0)
    outputs = {}
    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    pred = cross_val_predict(estimator, X, y, cv=cv)
    outputs["ordinary_stratified_5fold"] = {"metrics": score(y, pred), "fold_protocol": "StratifiedKFold(5, shuffle=True, random_state=0)"}
    for name, groups in (("held_out_design_group", design), ("held_out_design_replicate_group", design_rep)):
        pred = cross_val_predict(estimator, X, y, cv=balanced_group_folds(groups), groups=groups)
        outputs[name] = {"metrics": score(y, pred), "fold_protocol": "GroupKFold(5)", "group_count": len(set(groups))}
    result = {
        "source_ref": args.ref,
        "dataset_path": "data/phase1/l1_v2.jsonl",
        "n": len(rows),
        "class_counts": dict(Counter(y)),
        "features": FEATURES,
        "registered_evaluator": "src/level1_eval.py::tree_baseline",
        "sklearn_version": __import__("sklearn").__version__,
        "protocols": outputs,
        "interpretation": "Grouped scores are design-condition holdouts, not proof of unseen simulator-seed generalization.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    for name, val in outputs.items():
        m = val["metrics"]
        print(name, "BA=%.4f accuracy=%.4f macroF1=%.4f" % (m["balanced_accuracy"], m["accuracy"], m["macro_f1"]))


if __name__ == "__main__":
    main()
