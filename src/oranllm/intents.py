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
        g = [u for u in ues if u["traffic"] == "embb"]
        off = sum(u.get("offered_mbps") or 0 for u in g)
        return sum(u.get("throughput_mbps") or 0 for u in g) / off if off else 0.0
    if f == "sinr_coverage":
        ok = [u.get("sinr_db") is not None and not math.isnan(u["sinr_db"])
              and u["sinr_db"] >= intent["threshold"] for u in ues]
        return sum(ok) / len(ok) if ok else 0.0
    raise ValueError(f)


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
