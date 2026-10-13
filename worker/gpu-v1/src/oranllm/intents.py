"""Level-2 operator intents: a structured spec, the text shown to the LLM, and
the checker that scores a (re-)simulated KPM report against it.

v1 intents have a single constraint. Each family has a ladder of round
threshold values; the generator picks a level that the unchanged network
fails and that at least one oracle configuration meets.
"""

import math

# family -> definition. `better` is the direction in which the metric improves.
FAMILIES = {
    "urllc_delay": {
        "levels": [1, 2, 5, 10],  # ms, upper bound on mean URLLC delay
        "better": "lower",
        "text": "Reduce the mean downlink delay of the URLLC slice to at most {x:g} ms.",
    },
    "embb_delivery": {
        "levels": [0.95, 0.90, 0.80, 0.70],  # lower bound on delivered/offered eMBB traffic
        "better": "higher",
        "text": "Make the eMBB slice deliver at least {pct:g}% of its offered downlink traffic.",
    },
    "sinr_coverage": {
        "levels": [25, 20, 15, 10, 5, 0],  # dB; at least COVERAGE_SHARE of all UEs must reach it
        "better": "higher",
        "text": "Make sure at least 90% of all UEs have a downlink SINR of at least {x:g} dB.",
    },
}
COVERAGE_SHARE = 0.9

# No-harm guard: fixing the intent's slice must not cost the other slice more than
# this much of its delivered/offered ratio, relative to the unchanged network.
NO_HARM_DROP = 0.05
# Slices whose delivery the guard protects, per intent family.
GUARDED = {"urllc_delay": ["embb"], "embb_delivery": ["urllc"], "sinr_coverage": ["urllc", "embb"]}

# Which intent families make sense for each kind of degraded environment.
FAMILIES_FOR_ENV = {
    "congestion": ["urllc_delay", "embb_delivery"],
    "coverage": ["sinr_coverage", "embb_delivery"],
    "interference": ["sinr_coverage", "urllc_delay"],
    "slice_imbalance": None,  # decided by which slice is starved (see families_for)
}


def families_for(env_type, starved_slice=None):
    if env_type == "slice_imbalance":
        return ["urllc_delay"] if starved_slice == "urllc" else ["embb_delivery"]
    return FAMILIES_FOR_ENV[env_type]


def make(family, threshold):
    return {"family": family, "threshold": threshold}


def text(intent):
    f, x = intent["family"], intent["threshold"]
    return FAMILIES[f]["text"].format(x=x, pct=round(100 * x))


def value(intent, report):
    """The intent's metric for one simulator report (worst case if data is missing).

    urllc_delay:   mean over URLLC UEs of their mean delay; a UE that received
                   nothing counts as infinite delay.
    embb_delivery: total eMBB throughput / total eMBB offered load.
    sinr_coverage: fraction of all UEs whose SINR >= threshold (no data = fail).
    """
    ues = report["ues"]
    f = intent["family"]
    if f == "urllc_delay":
        d = [u.get("delay_ms") for u in ues if u["traffic"] == "urllc"]
        d = [math.inf if v is None or math.isnan(v) else v for v in d]
        return sum(d) / len(d) if d else math.inf
    if f == "embb_delivery":
        return delivery(report, "embb")
    if f == "sinr_coverage":
        ok = [u.get("sinr_db") is not None and not math.isnan(u["sinr_db"])
              and u["sinr_db"] >= intent["threshold"] for u in ues]
        return sum(ok) / len(ok) if ok else 0.0
    raise ValueError(f)


def guard_text(intent):
    names = {"urllc": "URLLC", "embb": "eMBB"}
    sl = " or ".join(names[s] for s in GUARDED[intent["family"]])
    other = "any slice" if len(GUARDED[intent["family"]]) > 1 else f"the {sl} slice"
    return (f"Do not reduce the delivered share of offered traffic of {other} by more than "
            f"{round(100 * NO_HARM_DROP)} percentage points.")


def delivery(report, slice_):
    """Total throughput / total offered load of one slice."""
    g = [u for u in report["ues"] if u["traffic"] == slice_]
    off = sum(u.get("offered_mbps") or 0 for u in g)
    return sum(u.get("throughput_mbps") or 0 for u in g) / off if off else 0.0


def harm(intent, report, noop_report):
    """Guarded slices whose delivery fell by more than NO_HARM_DROP vs. the no-op."""
    out = []
    for sl in GUARDED[intent["family"]]:
        before, after = delivery(noop_report, sl), delivery(report, sl)
        if after < before - NO_HARM_DROP:
            out.append(f"{sl} delivery {before:.2f} -> {after:.2f}")
    return out


def meets(intent, v):
    f, x = intent["family"], intent["threshold"]
    if f == "urllc_delay":
        return v <= x
    if f == "embb_delivery":
        return v >= x
    if f == "sinr_coverage":
        return v >= COVERAGE_SHARE
    raise ValueError(f)


def gain(intent, v, v_noop, v_best):
    """Normalised gain: 0 = no better than leaving the network alone, 1 = as good
    as the best oracle configuration. Can be negative, and can exceed 1."""
    if FAMILIES[intent["family"]]["better"] == "lower":
        v, v_noop, v_best = -v, -v_noop, -v_best
    if any(math.isinf(t) for t in (v, v_noop, v_best)):
        if math.isinf(v):
            return 0.0 if math.isinf(v_noop) else -1.0
        return 1.0 if math.isinf(v_noop) else 0.0
    span = v_best - v_noop
    return (v - v_noop) / span if span else 0.0


# --- noise band (Level 2 v1, option B) -------------------------------------------
# The simulator is deterministic, but any change reshuffles scheduling and traffic
# timing. The generator measures that noise per environment by re-simulating the
# unchanged network with the traffic start shifted by a few ms (NOISE_SHIFTS_MS),
# and keeps only intent levels the no-op fails, and some oracle config meets,
# by at least that margin. The margin is in the unit the threshold moves in:
#   urllc_delay:   relative change of the mean delay
#   embb_delivery: absolute change of the delivered ratio
#   sinr_coverage: dB change of the SINR that 90% of UEs reach
NOISE_SHIFTS_MS = [-1, 1, 2]
NOISE_FLOOR = {"urllc_delay": 0.02, "embb_delivery": 0.01, "sinr_coverage": 0.5}


def coverage_sinr(report):
    """The SINR (dB) that at least COVERAGE_SHARE of all UEs reach (no data = -inf)."""
    s = sorted((u["sinr_db"] if u.get("sinr_db") is not None and not math.isnan(u["sinr_db"])
                else -math.inf for u in report["ues"]), reverse=True)
    return s[math.ceil(COVERAGE_SHARE * len(s)) - 1] if s else -math.inf


def noise(family, noop_report, probe_reports):
    """Noise band of one family's metric, from re-runs of the unchanged network."""
    d = 0.0
    for p in probe_reports:
        if family == "urllc_delay":
            a, b = value(make(family, 0), noop_report), value(make(family, 0), p)
            if math.isinf(a) or math.isinf(b):
                d = max(d, 0.0 if a == b else 1.0)
            else:
                d = max(d, abs(b / a - 1) if a else 0.0)
        elif family == "embb_delivery":
            d = max(d, abs(delivery(p, "embb") - delivery(noop_report, "embb")))
        else:
            a, b = coverage_sinr(noop_report), coverage_sinr(p)
            if math.isinf(a) or math.isinf(b):
                d = max(d, 0.0 if a == b else 10.0)
            else:
                d = max(d, abs(b - a))
    return max(d, NOISE_FLOOR[family])


def shifted(intent, margin, harder):
    """The intent with its threshold moved by the noise margin (harder or easier)."""
    f, x = intent["family"], intent["threshold"]
    sign = 1 if harder else -1
    if f == "urllc_delay":
        return make(f, x * (1 - sign * margin))
    return make(f, x + sign * margin)


def robust_meets(intent, report, margin):
    s = shifted(intent, margin, True)
    return meets(s, value(s, report))


def robust_fails(intent, report, margin):
    s = shifted(intent, margin, False)
    return not meets(s, value(s, report))
