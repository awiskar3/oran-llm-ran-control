#!/usr/bin/env python3
"""Read-only audit of the corrected Phase 1 L1 design.

This deliberately avoids sklearn so it can run in the lightweight project
environment.  It implements a deterministic CART-style numeric tree sufficient
for the registered depth-four reference and compares ordinary stratification
with held-out design groups.  It never edits the frozen dataset.
"""
import argparse
import json
import math
import subprocess
from collections import Counter, defaultdict

FEATURES = [
    "n_cells", "rsrp", "sinr", "mcs", "bler", "nbr_gap",
    "urllc_thr_ratio", "urllc_loss", "urllc_delay",
    "embb_thr_ratio", "embb_loss", "embb_delay",
]
LABELS = ["normal", "congestion", "coverage", "interference", "slice_imbalance"]


def load_rows(ref):
    raw = subprocess.check_output(["git", "show", f"{ref}:data/phase1/l1_v2.jsonl"])
    return [json.loads(x) for x in raw.decode().splitlines() if x.strip()]


def feature_row(r):
    out = []
    for f in FEATURES:
        v = r["summary"].get(f, -1)
        out.append(99.0 if f == "nbr_gap" and v is None else (-1.0 if v is None else float(v)))
    return out


def gini(labels):
    n = len(labels)
    if not n:
        return 0.0
    c = Counter(labels)
    return 1.0 - sum((v / n) ** 2 for v in c.values())


class Node:
    def __init__(self, pred):
        self.pred, self.feature, self.threshold, self.left, self.right = pred, None, None, None, None


def fit_tree(X, y, indices, depth, max_depth):
    majority = Counter(y[i] for i in indices).most_common(1)[0][0]
    node = Node(majority)
    if depth >= max_depth or len(set(y[i] for i in indices)) == 1 or len(indices) < 2:
        return node
    parent = gini([y[i] for i in indices]) * len(indices)
    best = None
    for j in range(len(FEATURES)):
        vals = sorted({X[i][j] for i in indices})
        for a, b in zip(vals, vals[1:]):
            if a == b:
                continue
            t = (a + b) / 2.0
            li = [i for i in indices if X[i][j] <= t]
            ri = [i for i in indices if X[i][j] > t]
            if not li or not ri:
                continue
            loss = gini([y[i] for i in li]) * len(li) + gini([y[i] for i in ri]) * len(ri)
            candidate = (loss, j, t, li, ri)
            if best is None or candidate[:3] < best[:3]:
                best = candidate
    if best is None or best[0] >= parent - 1e-12:
        return node
    _, node.feature, node.threshold, li, ri = best
    node.left = fit_tree(X, y, li, depth + 1, max_depth)
    node.right = fit_tree(X, y, ri, depth + 1, max_depth)
    return node


def predict(node, row):
    while node.feature is not None:
        node = node.left if row[node.feature] <= node.threshold else node.right
    return node.pred


def metrics(y, p):
    recalls = []
    f1s = []
    for lab in LABELS:
        tp = sum(a == lab and b == lab for a, b in zip(y, p))
        fn = sum(a == lab and b != lab for a, b in zip(y, p))
        fp = sum(a != lab and b == lab for a, b in zip(y, p))
        recalls.append(tp / (tp + fn) if tp + fn else 0.0)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = recalls[-1]
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    acc = sum(a == b for a, b in zip(y, p)) / len(y)
    return {"accuracy": acc, "balanced_accuracy": sum(recalls) / len(recalls), "macro_f1": sum(f1s) / len(f1s), "recall": dict(zip(LABELS, recalls))}


def folds_stratified(y, k=5):
    buckets = defaultdict(list)
    for i, lab in enumerate(y):
        buckets[lab].append(i)
    folds = [[] for _ in range(k)]
    for lab in LABELS:
        for j, i in enumerate(buckets[lab]):
            folds[j % k].append(i)
    return folds


def folds_group(groups, k=5):
    by = defaultdict(list)
    for i, g in enumerate(groups):
        by[g].append(i)
    ordered = sorted(by.items(), key=lambda kv: (-len(kv[1]), str(kv[0])))
    folds = [[] for _ in range(k)]
    sizes = [0] * k
    for _, ids in ordered:
        j = min(range(k), key=lambda x: (sizes[x], x))
        folds[j].extend(ids)
        sizes[j] += len(ids)
    return folds


def evaluate(X, y, folds):
    pred = [None] * len(y)
    for test in folds:
        test_set = set(test)
        train = [i for i in range(len(y)) if i not in test_set]
        tree = fit_tree(X, y, train, 0, 4)
        for i in test:
            pred[i] = predict(tree, X[i])
    return metrics(y, pred), pred


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="phase1-benchmark")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = load_rows(args.ref)
    X = [feature_row(r) for r in rows]
    y = [r["label"] for r in rows]
    # ID suffix is the replicate. The remaining stratum is the shared design cell.
    design = [tuple(r["stratum"][1:]) for r in rows]
    design_rep = [tuple(r["stratum"][1:]) + (r["id"].rsplit("-", 1)[-1],) for r in rows]
    out = {
        "source_ref": args.ref,
        "dataset_path": "data/phase1/l1_v2.jsonl",
        "n": len(rows),
        "class_counts": dict(Counter(y)),
        "features": FEATURES,
        "group_counts": {"design": len(set(design)), "design_plus_replicate": len(set(design_rep))},
        "protocols": {},
    }
    for name, groups in [("ordinary_stratified_5fold", None), ("held_out_design_5fold", design), ("held_out_design_replicate_5fold", design_rep)]:
        folds = folds_stratified(y) if groups is None else folds_group(groups)
        m, pred = evaluate(X, y, folds)
        out["protocols"][name] = {"metrics": m, "fold_sizes": [len(f) for f in folds], "predictions": pred}
    with open(args.out, "w") as f:
        json.dump(out, f, indent=2)
    for name, v in out["protocols"].items():
        m = v["metrics"]
        print(name, "BA=%.4f accuracy=%.4f macroF1=%.4f" % (m["balanced_accuracy"], m["accuracy"], m["macro_f1"]))


if __name__ == "__main__":
    main()
