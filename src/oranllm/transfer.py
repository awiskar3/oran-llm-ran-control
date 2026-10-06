"""Strict external L1 adapter: no synthetic root-cause labels inferred from KPIs."""
import math

LABELS = {'normal', 'congestion', 'coverage', 'interference', 'slice_imbalance'}
REQUIRED = {'cell_id', 'imsi', 'traffic', 'rsrp_dbm', 'sinr_db', 'throughput_mbps',
            'offered_mbps', 'loss_pct', 'delay_ms'}


def adapt(item, source, license_id, source_hash):
    """Accept reviewed labels and unit-normalized measurements with provenance.

    Mapping from native trace units is source-specific and must be reviewed.
    Missing measurements are not invented. Ambiguous/combined faults stay out
    of the single-root-cause transfer test and are retained by the source owner.
    """
    if not source or not license_id or not source_hash:
        raise ValueError('source, license, and immutable source hash required')
    if item.get('label') not in LABELS or not item.get('label_evidence'):
        raise ValueError('independently supported compatible root cause required')
    ues = item.get('report', {}).get('ues', [])
    if not ues:
        raise ValueError('measurements required')
    for ue in ues:
        if REQUIRED - ue.keys():
            raise ValueError('missing native measurements; do not impute unsupported fields')
        for k in REQUIRED - {'cell_id', 'imsi', 'traffic'}:
            v=ue[k]
            if v is not None and (not isinstance(v,(float,int)) or not math.isfinite(v)):
                raise ValueError('finite numeric units or explicit null required')
    return {**item, 'external_provenance': dict(source=source, license=license_id, source_sha256=source_hash)}
