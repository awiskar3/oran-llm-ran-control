"""Randomised scenario generators for the Level-1 network-state classes.

Each class is a *root cause* an O-RAN operator (or rApp/xApp) would want to
diagnose from E2SM-KPM style measurements. Parameters are sampled from
class-specific ranges so that no two scenarios are identical and the label
must be inferred from the KPIs, not memorised from a fixed configuration.

The UE-to-gNB distance and topology are *never* shown to the LLM; only the
per-UE KPM report is.
"""

import random

from .sim import DEFAULT_KNOBS, MAX_TOTAL_BANDWIDTH

CLASSES = {
    "normal": "The network is healthy: good radio conditions and enough capacity; "
              "all traffic is delivered with low delay and negligible loss.",
    "congestion": "The cell is overloaded: radio conditions are good but offered traffic "
                  "exceeds capacity on both slices, causing queueing delay, loss and throughput "
                  "below offered load.",
    "coverage": "Coverage problem: UEs are far from the cell or transmit power is too low, "
                "so received power and SINR are low for most UEs, leading to low MCS, high "
                "BLER and degraded throughput.",
    "interference": "Inter-cell interference: several nearby cells reuse the same spectrum; "
                    "serving signal power is adequate but neighbour-cell signals are almost as "
                    "strong, so SINR/MCS are degraded, especially for UEs between cells.",
    "slice_imbalance": "Slice resource imbalance: one slice (URLLC or eMBB) is starved of "
                       "resources and shows high delay/loss while the other slice is lightly "
                       "loaded and performing well; radio conditions are good.",
}


def _u(rng, a, b, nd=0):
    v = rng.uniform(a, b)
    return round(v, nd) if nd else int(round(v))


def _wide_carriers(rng):
    """Generous carrier bandwidths that stay within the operator's spectrum budget."""
    bw1 = rng.choice([40e6, 50e6])
    bw2 = rng.choice([b for b in (50e6, 80e6) if bw1 + b <= MAX_TOTAL_BANDWIDTH])
    return {"bandwidthBand1": bw1, "bandwidthBand2": bw2}


def sample(label, seed):
    rng = random.Random(f"{label}-{seed}")
    # Every class uses 2 or 3 cells so the number of cells in the report carries
    # no information about the label; only the inter-site distance differs.
    n_cells = rng.choice([2, 3])
    p = dict(DEFAULT_KNOBS)
    p.update({"RngRun": seed, "ueSpeed": rng.choice([0, 0, 1.5, 3]),
              "simTime": "800ms", "appStartTime": "300ms",
              "packetSizeUll": 100, "packetSizeBe": 1252})

    if label == "normal":
        p.update(gNbNum=n_cells, interSiteDistance=_u(rng, 150, 300),
                 ueNumPergNb=_u(rng, 2, 6), ueDistance=_u(rng, 5, 25), ueAreaSize=_u(rng, 10, 30),
                 lambdaUll=_u(rng, 500, 2000), lambdaBe=_u(rng, 300, 1500),
                 totalTxPower=_u(rng, 35, 43),
                 **_wide_carriers(rng))
    elif label == "congestion":
        bw1, bw2 = rng.choice([10e6, 20e6]), rng.choice([10e6, 20e6])
        p.update(gNbNum=n_cells, interSiteDistance=_u(rng, 150, 300),
                 ueNumPergNb=_u(rng, 8, 14), ueDistance=_u(rng, 5, 20), ueAreaSize=_u(rng, 10, 25),
                 lambdaUll=_u(rng, 12000, 25000), lambdaBe=_u(rng, 3000, 6000),
                 totalTxPower=_u(rng, 35, 43),
                 bandwidthBand1=bw1, bandwidthBand2=bw2,
                 numerologyBwp1=2 if bw1 >= 20e6 else 1, numerologyBwp2=1)
    elif label == "coverage":
        # Sites far enough apart that far UEs still attach to their own cell.
        p.update(gNbNum=n_cells, interSiteDistance=_u(rng, 450, 600),
                 ueNumPergNb=_u(rng, 2, 6), ueDistance=_u(rng, 140, 190), ueAreaSize=_u(rng, 20, 50),
                 lambdaUll=_u(rng, 500, 2000), lambdaBe=_u(rng, 300, 1500),
                 totalTxPower=_u(rng, 20, 26),
                 **_wide_carriers(rng))
    elif label == "interference":
        isd = _u(rng, 30, 60)
        p.update(gNbNum=n_cells, interSiteDistance=isd,
                 ueNumPergNb=_u(rng, 3, 5), ueDistance=round(isd * rng.uniform(0.4, 0.5)),
                 ueAreaSize=max(3, round(isd * 0.1)),
                 lambdaUll=_u(rng, 1000, 3000), lambdaBe=_u(rng, 1500, 3000),
                 totalTxPower=_u(rng, 38, 46),
                 **_wide_carriers(rng))
    elif label == "slice_imbalance":
        starved = rng.choice(["urllc", "embb"])
        p.update(gNbNum=n_cells, interSiteDistance=_u(rng, 150, 300),
                 ueNumPergNb=_u(rng, 8, 12), ueDistance=_u(rng, 5, 20), ueAreaSize=_u(rng, 10, 25),
                 totalTxPower=_u(rng, 35, 43))
        if starved == "urllc":
            p.update(lambdaUll=_u(rng, 15000, 30000), lambdaBe=_u(rng, 300, 1000),
                     bandwidthBand1=10e6, numerologyBwp1=1, bandwidthBand2=100e6, numerologyBwp2=2)
        else:
            p.update(lambdaUll=_u(rng, 300, 1000), lambdaBe=_u(rng, 3000, 6000),
                     bandwidthBand1=100e6, numerologyBwp1=3, bandwidthBand2=10e6, numerologyBwp2=1)
        p["_starved_slice"] = starved
    else:
        raise ValueError(label)
    return p


def sim_params(p):
    """Strip bookkeeping keys (prefixed with '_') before handing to the simulator."""
    return {k: v for k, v in p.items() if not k.startswith("_")}


def sample_v2(label, seed, cells, load_bin, traffic_mix, severity, starved_slice=None):
    """Balanced nuisance design; identical traffic distribution in every class.

    UE counts are even to retain exact slice composition. Per-cell offered
    load is controlled, not increased mechanically with UE count. Packet
    size/rate combinations preserve offered bits while varying traffic mix.
    """
    p = sample(label, seed)
    # This ns-3 revision otherwise overrides QoS routing after an autonomous
    # same-cell primary-BWP switch. Keep the experimental slices on their
    # assigned carriers; the large hysteresis disables this unplanned control.
    p['ns3::NrUeRrc::BwpSwitchHysteresis'] = 1000
    ues = (4, 8, 12)[load_bin]
    p.update(gNbNum=cells, ueNumPergNb=ues, ueSpeed=0, urllcShare=(.25,.75)[traffic_mix],
             packetSizeUll=(100, 200)[traffic_mix],
             packetSizeBe=(1252, 626)[traffic_mix])
    # Two independent offered-load mixes, crossed with every root cause.
    ull_mbps, be_mbps = ((18, 20), (24, 15))[traffic_mix]
    n_ull = round(ues * p['urllcShare'])
    p.update(lambdaUll=round(ull_mbps * 1e6 / (n_ull * p['packetSizeUll'] * 8)),
             lambdaBe=round(be_mbps * 1e6 / ((ues - n_ull) * p['packetSizeBe'] * 8)))
    if label in ('normal', 'congestion', 'slice_imbalance'):
        p.update(totalTxPower=46, ueDistance=3, ueAreaSize=2, interSiteDistance=300)
    if label == 'normal':
        p.update(bandwidthBand1=(40e6,10e6)[severity], bandwidthBand2=(80e6,10e6)[severity],
                 numerologyBwp1=(4,1)[severity], numerologyBwp2=2, totalTxPower=46,
                 ueDistance=3, ueAreaSize=2, interSiteDistance=300)
    elif label == 'congestion':
        p.update(bandwidthBand1=(3.5e6, 2e6)[severity], bandwidthBand2=(3.5e6, 2e6)[severity],
                 numerologyBwp1=0, numerologyBwp2=0)
    elif label == 'coverage':
        p.update(totalTxPower=(24, 20)[severity], ueDistance=(160, 190)[severity])
    elif label == 'interference':
        p.update(interSiteDistance=(50, 30)[severity], ueDistance=(23, 14)[severity], ueAreaSize=3)
    else:
        # Both slices have the same offered traffic as all other classes.
        starved = starved_slice or ('urllc' if seed % 2 else 'embb')
        p['_starved_slice'] = starved
        p.update(bandwidthBand1=(3.5e6, 2e6)[severity] if starved == 'urllc' else 100e6,
                 bandwidthBand2=100e6 if starved == 'urllc' else (3.5e6, 2e6)[severity],
                 numerologyBwp1=0 if starved == 'urllc' else 3, numerologyBwp2=2 if starved == 'urllc' else 0)
    p.update(_design='phase1-v2', _load_bin=load_bin, _traffic_mix=traffic_mix,
             _severity=severity)
    return p
