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
CACHE_DIR = os.path.join(REPO, "data", "sim_cache")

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
    "scheduler":      {"type": "str", "choices": ["RR", "PF", "MR", "Qos"],
                       "desc": "MAC scheduler: RR round robin, PF proportional fair, MR max-rate, Qos QoS-aware"},
}
# Combined spectrum budget: the operator owns at most this much across both carriers.
MAX_TOTAL_BANDWIDTH = 120e6

DEFAULT_KNOBS = {
    "totalTxPower": 35,
    "cellPowerOffsets": "",
    "bandwidthBand1": 50e6,
    "bandwidthBand2": 50e6,
    "numerologyBwp1": 4,
    "numerologyBwp2": 2,
    "scheduler": "RR",
}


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
    with open(os.path.join(REPO, "sim", "oran-kpm-scenario.cc"), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:8]


SIM_VERSION = _sim_version()


def key(params):
    blob = json.dumps(_canon(params), sort_keys=True) + SIM_VERSION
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
    with open(cache_path + ".tmp", "w") as f:
        json.dump(result, f)
    os.replace(cache_path + ".tmp", cache_path)
    return result


def run_many(param_list, workers=None, on_done=None):
    """Run simulations concurrently (processes are external, so threads suffice)."""
    workers = workers or max(1, (os.cpu_count() or 2) - 2)
    results = [None] * len(param_list)

    def job(i):
        try:
            results[i] = run(param_list[i])
        except Exception as e:  # keep going; caller decides what to do
            results[i] = {"params": param_list[i], "error": str(e)}
        if on_done:
            on_done(i, results[i])

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(job, range(len(param_list))))
    return results
