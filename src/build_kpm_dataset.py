#!/usr/bin/env python3
"""
build_kpm_dataset.py

Walks data/<label>/<run_id>/ (produced by run_experiments.py), reads the raw
5G-LENA trace files in each run folder, bins them into fixed time windows per
UE, and emits one row per (label, run_id, window, ue_id, cell_id) with the
KPM-style metrics defined in config/kpm_config.yaml.

Output: data/kpm_dataset.csv
    label, run_id, window_start_s, imsi, cell_id, sinr_db, mcs, dl_mcs,
    ul_mcs, dl_sched_bytes, dl_pdcp_bytes, dl_pdcp_delay_ms, ...

Usage:
    pip3 install pandas pyyaml --break-system-packages
    python3 build_kpm_dataset.py --config config/kpm_config.yaml --data-dir data
"""

import argparse
import glob
import os
import sys

try:
    import pandas as pd
    import yaml
except ImportError:
    sys.exit("Missing dependency. Install with: pip3 install pandas pyyaml --break-system-packages")


def read_trace_file(path: str) -> pd.DataFrame:
    """5G-LENA / ns-3 trace files are whitespace- or tab-separated with a header row."""
    try:
        return pd.read_csv(path, sep=r"\s+", engine="python")
    except Exception as e:
        print(f"    ! could not parse {path}: {e}")
        return pd.DataFrame()


def find_column(df: pd.DataFrame, candidates):
    for c in candidates:
        if c in df.columns:
            return c
    return None


def process_source(df: pd.DataFrame, source_cfg: dict, cfg: dict):
    """Bin one trace file's rows into (window, ue, cell) groups and aggregate metrics."""
    time_col = find_column(df, cfg["time_column_candidates"])
    ue_col = find_column(df, cfg["ue_id_column_candidates"])
    cell_col = find_column(df, cfg["cell_id_column_candidates"])

    if time_col is None or ue_col is None:
        print(f"    ! skipping {source_cfg['name']}: no recognizable time/UE-id column "
              f"(found columns: {list(df.columns)})")
        return None

    window_sec = cfg["window_sec"]
    df = df.copy()
    df["window_start_s"] = (df[time_col].astype(float) // window_sec) * window_sec

    group_cols = ["window_start_s", ue_col]
    if cell_col:
        group_cols.append(cell_col)

    agg_map = {}
    rename_map = {}
    for raw_col, spec in source_cfg.get("metrics", {}).items():
        if raw_col not in df.columns:
            continue
        agg_map[raw_col] = spec["agg"]
        rename_map[raw_col] = spec["output"]

    if not agg_map:
        print(f"    ! skipping {source_cfg['name']}: none of its configured metric "
              f"columns were found (found columns: {list(df.columns)})")
        return None

    grouped = df.groupby(group_cols, as_index=False).agg(agg_map)
    grouped = grouped.rename(columns={ue_col: "imsi", **({cell_col: "cell_id"} if cell_col else {}), **rename_map})
    return grouped


def merge_sources(frames):
    frames = [f for f in frames if f is not None and not f.empty]
    if not frames:
        return pd.DataFrame()
    keys = ["window_start_s", "imsi"]
    if "cell_id" in frames[0].columns:
        keys.append("cell_id")
    merged = frames[0]
    for f in frames[1:]:
        common_keys = [k for k in keys if k in f.columns and k in merged.columns]
        merged = pd.merge(merged, f, on=common_keys, how="outer")
    return merged


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/kpm_config.yaml")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--out", default="data/kpm_dataset.csv")
    args = parser.parse_args()

    with open(args.config) as f:
        cfg = yaml.safe_load(f)

    all_rows = []

    label_dirs = sorted(glob.glob(os.path.join(args.data_dir, "*")))
    for label_dir in label_dirs:
        if not os.path.isdir(label_dir):
            continue
        label = os.path.basename(label_dir)

        run_dirs = sorted(glob.glob(os.path.join(label_dir, "*")))
        for run_dir in run_dirs:
            if not os.path.isdir(run_dir):
                continue
            run_id = os.path.basename(run_dir)
            print(f"Processing {label}/{run_id} ...")

            source_frames = []
            for source_cfg in cfg["sources"]:
                matches = [
                    p for p in glob.glob(os.path.join(run_dir, "*"))
                    if source_cfg["pattern"].lower() in os.path.basename(p).lower()
                ]
                if not matches:
                    continue
                df = read_trace_file(matches[0])
                if df.empty:
                    continue
                processed = process_source(df, source_cfg, cfg)
                if processed is not None:
                    source_frames.append(processed)

            if not source_frames:
                print(f"    (no recognized trace files in {run_dir}, skipping)")
                continue

            merged = merge_sources(source_frames)
            if merged.empty:
                continue

            merged.insert(0, "run_id", run_id)
            merged.insert(0, "label", label)
            all_rows.append(merged)

    if not all_rows:
        sys.exit("No data found. Did run_experiments.py collect *.txt trace files "
                  "(use --output-files '*.txt,*.xml')?")

    dataset = pd.concat(all_rows, ignore_index=True)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    dataset.to_csv(args.out, index=False)
    print(f"\nWrote {len(dataset)} rows, {dataset.shape[1]} columns -> {args.out}")
    print(f"Columns: {list(dataset.columns)}")


if __name__ == "__main__":
    main()
