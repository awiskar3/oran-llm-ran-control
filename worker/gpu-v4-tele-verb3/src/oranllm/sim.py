"""Thin wrapper around the ns-3 / 5G-LENA `oran-kpm-scenario` program.

A *scenario* is a dict of command-line parameters. `run()` executes one
simulation and returns the parsed per-UE KPM report, caching results on disk
keyed by the parameter hash so repeated evaluations (e.g. the same knob
setting proposed by two different LLMs) never re-simulate.
"""

import glob
import hashlib
import json
import os
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

NS3_DIR = os.path.expanduser(os.environ.get("NS3_DIR", "~/projects/ns-3-dev"))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE_DIR = os.environ.get("SIM_CACHE_DIR", os.path.join(REPO, "data", "sim_cache"))

# Knobs an O-RAN controller (RIC/SMO) can actually change. Everything else in a
# scenario (UE count, positions, traffic, topology) describes the environment.
KNOBS = {
    "totalTxPower":   {"type": "float", "min": 20, "max": 46, "unit": "dBm",
                       "desc": "gNB total transmit power (split across both carriers by bandwidth)"},
    "cellPowerOffsets": {"type": "list[float]", "min": -20, "max": 0, "unit": "dB",
                         "desc": "per-cell power offset relative to totalTxPower, one value per cell (e.g. '0,-6,0')"},
    "bandwidthBand1": {"type": "float", "choices": [10e6, 20e6, 40e6, 50e6, 80e6, 100e6], "unit": "Hz",
                       "desc": "bandwidth of carrier 1, which carries the URLLC slice"},
    "bandwidthBand2": {"type": "float", "choices": [10e6, 20e6, 40e6, 50e6, 80e6, 100e6], "unit": "Hz",
                       "desc": "bandwidth of carrier 2, which carries the eMBB slice"},
    "numerologyBwp1": {"type": "int", "choices": [0, 1, 2, 3, 4],
                       "desc": "5G NR numerology (subcarrier spacing 15*2^mu kHz) of the URLLC carrier"},
    "numerologyBwp2": {"type": "int", "choices": [0, 1, 2, 3, 4],
                       "desc": "5G NR numerology of the eMBB carrier"},
    # "Qos" is left out: 5G-LENA's OFDMA QoS scheduler crashes in most scenarios (Level 2 M0).
    "scheduler":      {"type": "str", "choices": ["RR", "PF", "MR"],
                       "desc": "MAC scheduler: RR round robin, PF proportional fair, MR max-rate"},
}
# Combined spectrum budget: the operator owns at most this much across both carriers.
MAX_TOTAL_BANDWIDTH = 120e6

# A carrier with fewer PRBs than this never schedules anything.
MIN_PRBS = 8

DEFAULT_KNOBS = {
    "totalTxPower": 35,
    "cellPowerOffsets": "",
    "bandwidthBand1": 50e6,
    "bandwidthBand2": 50e6,
    "numerologyBwp1": 4,
    "numerologyBwp2": 2,
    "scheduler": "RR",
}


def prbs(bandwidth, numerology):
    """Number of PRBs on a carrier: BW / (12 subcarriers * 15 kHz * 2^mu)."""
    return bandwidth / (12 * 15e3 * 2 ** numerology)


def parse_offsets(value, n_cells):
    """cellPowerOffsets as a list of n_cells floats ('' or missing entries = 0 dB)."""
    if isinstance(value, (list, tuple)):
        vals = [float(v) for v in value]
    else:
        vals = [float(t) for t in str(value).split(",") if t.strip() != ""]
    return vals + [0.0] * (n_cells - len(vals))


def format_offsets(vals):
    """Canonical string form; all-zero offsets become '' so they share a cache entry."""
    if all(v == 0 for v in vals):
        return ""
    return ",".join(f"{v:g}" for v in vals)


def validate_knobs(knobs, n_cells):
    """Check a full knob setting. Returns a list of problems (empty = valid)."""
    errs = []
    for k in KNOBS:
        if k not in knobs:
            errs.append(f"missing {k}")
    for k, v in knobs.items():
        spec = KNOBS.get(k)
        if spec is None:
            errs.append(f"unknown knob {k}")
        elif k == "cellPowerOffsets":
            try:
                vals = parse_offsets(v, n_cells)
            except (TypeError, ValueError):
                errs.append(f"{k}: not a list of numbers: {v!r}")
                continue
            if len(vals) != n_cells:
                errs.append(f"{k}: {len(vals)} values for {n_cells} cells")
            if any(not spec["min"] <= x <= spec["max"] for x in vals):
                errs.append(f"{k}: values must be in [{spec['min']}, {spec['max']}] dB")
        elif "choices" in spec:
            if v not in spec["choices"]:
                errs.append(f"{k}={v!r} not in {spec['choices']}")
        elif not isinstance(v, (int, float)) or not spec["min"] <= v <= spec["max"]:
            errs.append(f"{k}={v!r} outside [{spec['min']}, {spec['max']}]")
    if errs:
        return errs
    if knobs["bandwidthBand1"] + knobs["bandwidthBand2"] > MAX_TOTAL_BANDWIDTH:
        errs.append(f"total bandwidth exceeds {MAX_TOTAL_BANDWIDTH / 1e6:.0f} MHz")
    for b in ("1", "2"):
        n = prbs(knobs["bandwidthBand" + b], knobs["numerologyBwp" + b])
        if n < MIN_PRBS:
            errs.append(f"carrier {b} has {n:.1f} PRBs (< {MIN_PRBS})")
    return errs


def binary():
    hits = glob.glob(os.path.join(NS3_DIR, "build", "scratch", "*oran-kpm-scenario*"))
    if not hits:
        raise FileNotFoundError(
            "oran-kpm-scenario not built. Run: ln -s $PWD/sim/oran-kpm-scenario.cc "
            f"{NS3_DIR}/scratch/ && (cd {NS3_DIR} && ./ns3 build scratch/oran-kpm-scenario)")
    return hits[0]


def _canon(params):
    out = {}
    for k in sorted(params):
        v = params[k]
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        out[k] = v
    return out


def _sim_version():
    """Hash of the simulator source, so editing it invalidates cached results."""
    with open(os.environ.get("SIM_SOURCE", os.path.join(REPO, "sim", "oran-kpm-scenario.cc")), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:8]


SIM_VERSION = _sim_version()


def key(params):
    version = SIM_VERSION
    if os.environ.get("PHASE1_SIM"):
        from .provenance import file_hash
        version += file_hash(binary())
    blob = json.dumps(_canon(params), sort_keys=True) + version
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def run(params, timeout=1800, use_cache=True):
    """Run one simulation. Returns dict(params, ues, duration_sec) or raises."""
    params = _canon(params)
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(CACHE_DIR, key(params) + ".json")
    if use_cache and os.path.exists(cache_path):
        with open(cache_path) as f:
            return json.load(f)

    with tempfile.TemporaryDirectory() as tmp:
        args = [binary()] + [f"--{k}={v}" for k, v in params.items() if v != ""]
        args += [f"--outputDir={tmp}", "--simTag=kpm"]
        t0 = time.time()
        proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        if proc.returncode != 0:
            raise RuntimeError(f"simulation failed ({proc.returncode}): {proc.stderr[-2000:]}")
        with open(os.path.join(tmp, "kpm.json")) as f:
            report = json.load(f)

    result = {"params": params, "duration_sec": round(time.time() - t0, 2), **report}
    with tempfile.NamedTemporaryFile(mode="w", dir=CACHE_DIR, suffix=".tmp", delete=False) as f:
        json.dump(result, f)
        temp_path = f.name
    os.replace(temp_path, cache_path)
    return result


def run_retry(params, attempts=3, **kwargs):
    """Retry transient execution failures without changing scenario identity."""
    for attempt in range(attempts):
        try:
            return run(params, **kwargs)
        except (RuntimeError, subprocess.TimeoutExpired, OSError):
            if attempt == attempts - 1:
                raise
            time.sleep(attempt + 1)


def run_many(param_list, workers=None, on_done=None):
    """Run simulations concurrently (processes are external, so threads suffice)."""
    workers = workers or max(1, (os.cpu_count() or 2) - 2)
    results = [None] * len(param_list)

    def job(i):
        try:
            results[i] = run_retry(param_list[i])
        except Exception as e:  # keep going; caller decides what to do
            results[i] = {"params": param_list[i], "error": str(e)}
        if on_done:
            on_done(i, results[i])

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(job, range(len(param_list))))
    return results
