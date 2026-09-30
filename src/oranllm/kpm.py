"""Turn a raw simulator report into (a) cell/slice summary features and
(b) the E2SM-KPM-style text report that is shown to the LLM."""

import math

import pandas as pd

# Columns exposed to the LLM. distance_m, tb_count, raw packet counts and all
# configuration parameters are deliberately hidden: an xApp only sees KPMs.
KPM_COLUMNS = [
    ("cell_id", "Cell"),
    ("imsi", "UE"),
    ("traffic", "Slice"),
    ("rsrp_dbm", "RSRP(dBm)"),
    ("best_neighbor_rsrp_dbm", "NbrRSRP(dBm)"),
    ("rsrq_db", "RSRQ(dB)"),
    ("sinr_db", "SINR(dB)"),
    ("mcs", "MCS"),
    ("bler", "BLER"),
    ("offered_mbps", "Offered(Mbps)"),
    ("throughput_mbps", "Thp(Mbps)"),
    ("loss_pct", "Loss(%)"),
    ("delay_ms", "Delay(ms)"),
    ("jitter_ms", "Jitter(ms)"),
]


def ue_frame(report):
    return pd.DataFrame(report["ues"])


def summary(report):
    """Per-slice aggregates used for label verification and baselines."""
    df = ue_frame(report)
    out = {"n_cells": int(df.cell_id.nunique()), "n_ues": int(len(df))}
    for sl in ("urllc", "embb"):
        g = df[df.traffic == sl]
        if g.empty:
            continue
        off = g.offered_mbps.sum()
        out.update({
            f"{sl}_thr_ratio": float(g.throughput_mbps.sum() / off) if off else math.nan,
            f"{sl}_loss": float(g.loss_pct.mean()),
            f"{sl}_delay": float(g.delay_ms.mean()) if g.delay_ms.notna().any() else math.nan,
        })
    out.update({
        "rsrp": float(df.rsrp_dbm.mean()),
        "sinr": float(df.sinr_db.mean()) if df.sinr_db.notna().any() else math.nan,
        "mcs": float(df.mcs.mean()) if df.mcs.notna().any() else math.nan,
        "bler": float(df.bler.mean()) if df.bler.notna().any() else math.nan,
        "nbr_gap": float((df.rsrp_dbm - df.best_neighbor_rsrp_dbm).mean())
        if df.best_neighbor_rsrp_dbm.notna().any() else math.nan,
    })
    return out


def symptoms_match(label, s):
    """True if the scenario visibly exhibits its intended root cause.

    Randomised sampling occasionally produces a scenario whose intended cause
    is not observable (e.g. a far UE that still has line of sight). Those are
    dropped so the benchmark only contains diagnosable cases.
    """
    thr_u, thr_e = s.get("urllc_thr_ratio", 1), s.get("embb_thr_ratio", 1)
    good_radio = s["sinr"] > 15 if not math.isnan(s["sinr"]) else False
    if label == "normal":
        return (min(thr_u, thr_e) > 0.97 and max(s["urllc_loss"], s["embb_loss"]) < 2
                and max(s["urllc_delay"], s["embb_delay"]) < 5 and good_radio)
    if label == "congestion":
        return thr_u < 0.9 and thr_e < 0.9 and good_radio
    if label == "coverage":
        return s["rsrp"] < -115 and (math.isnan(s["sinr"]) or s["sinr"] < 10) and min(thr_u, thr_e) < 0.95
    if label == "interference":
        return (s["nbr_gap"] < 10 and s["bler"] > 0.08 and s["rsrp"] > -110
                and (min(thr_u, thr_e) < 0.99 or max(s["urllc_delay"], s["embb_delay"]) > 5))
    if label == "slice_imbalance":
        return good_radio and min(thr_u, thr_e) < 0.9 and max(thr_u, thr_e) > 0.97
    raise ValueError(label)


def _fmt(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "NA"
    if isinstance(v, float):
        return f"{v:.2f}" if abs(v) < 100 else f"{v:.1f}"
    return str(v)


def to_text(report, include_neighbor=True):
    """Render the per-UE KPM report as a compact pipe-separated table."""
    df = ue_frame(report).sort_values(["cell_id", "traffic", "imsi"])
    cols = [(c, h) for c, h in KPM_COLUMNS if include_neighbor or c != "best_neighbor_rsrp_dbm"]
    lines = [" | ".join(h for _, h in cols)]
    for _, r in df.iterrows():
        lines.append(" | ".join(_fmt(r.get(c)) for c, _ in cols))
    period = report.get("flow_duration_s", 0.5)
    header = (f"E2SM-KPM report, DL, {df.cell_id.nunique()} cell(s), {len(df)} UE(s), "
              f"measurement period {period:.1f} s. NbrRSRP = strongest neighbour-cell RSRP "
              f"(NA = no neighbour cell detected). NA in radio columns = no data decoded.")
    return header + "\n" + "\n".join(lines)
