# Carrier-routing validity correction

The installed NR revision `cedceadda17392c90587fb9400eb9b1f8c236713`
implements automatic same-cell primary-BWP switching. Its default
`NrUeRrc::BwpSwitchHysteresis` is 3 dB. `BwpManagerGnb::GetBwpIndex`
then uses a per-UE primary-BWP override ahead of the configured QoS mapping.
Consequently, changing a slice's bandwidth can move its traffic onto the
other slice's carrier. The apparent capacity and slice-allocation effects
are then inconsistent with the benchmark's stated routing.

This was detected in calibration, before freezing the main L1 dataset.
Some URLLC UEs delivered 9.12 Mbps each over a nominal 1.5 MHz carrier,
with transport-block counts consistent with the other carrier's numerology.
A diagnostic with exactly the same seed and traffic, setting
`--ns3::NrUeRrc::BwpSwitchHysteresis=1000`, reduced URLLC delivery to about
1.82–1.86 Mbps per UE while eMBB delivered about 15.64 of 15.68 Mbps.
The diagnostic reports are preserved under `data/phase1/pilots/routing/`.

The corrected Phase 1 configurations explicitly set that hysteresis to
1000 dB, preventing any physically plausible received-power difference
from activating the unplanned carrier switch. This is a fixed-routing,
static two-slice experiment, not a handover benchmark. The setting is part
of each simulator parameter hash and L2 environment, and applies to all
model proposals and oracle/noise simulations. The simulator source and
binary remain unchanged, and the external ns-3 worktree was not modified.

The four earlier L2 tasks and their generation identity are preserved in
`data/phase1/pilots/l2_autonomous_bwp_routing/`. They are excluded from
the primary benchmark. Cached simulations remain distinct because the
corrected parameter dictionaries include the routing setting. No historical
v1 task or result was rewritten.

All earlier capacity pilots are diagnostic evidence, not final benchmark
data. Full generation must retain the original symptom filters and exact
factorial quotas; favorable pilot behavior alone does not establish validity.
