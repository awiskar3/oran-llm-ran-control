#!/usr/bin/env python3
"""Snapshot immutable cache provenance; reject unexplained current namespace keys."""
import datetime
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import sim,scenarios
from oranllm.provenance import file_hash,digest,revision


def expected_key(params,binary_sha256):
    blob=json.dumps(sim._canon(params),sort_keys=True)+sim.SIM_VERSION+binary_sha256
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def main():
    if not __import__('os').environ.get('PHASE1_SIM'):
        raise RuntimeError('Explicit Phase 1 simulation environment required')
    binary_sha=file_hash(sim.binary());cache=Path(sim.CACHE_DIR)
    files=sorted(cache.glob('*.json'));entries={}
    for path in files:
        report=json.loads(path.read_text());key=expected_key(report['params'],binary_sha)
        if key!=path.stem:
            raise ValueError(f'Unexplained cache source/binary/parameter identity: {path}')
        entries[path.name]=dict(sha256=file_hash(path),rng_run=report['params']['RngRun'])
    data=Path('data/phase1/l1_v2.jsonl');items=[json.loads(s) for s in data.read_text().splitlines()]
    referenced={r['id']:expected_key(scenarios.sim_params(r['scenario']),binary_sha)+'.json' for r in items}
    if any(name not in entries for name in referenced.values()):
        raise ValueError('Missing cache file for frozen L1 item')
    for item in items:
        cached=json.loads((cache/referenced[item['id']]).read_text())
        scientific=lambda r:{k:v for k,v in r.items() if k!='duration_sec'}
        if digest(scientific(cached))!=digest(scientific(item['report'])):
            raise ValueError('Frozen L1 report disagrees with cache: '+item['id'])
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out=Path('reports/phase1/cache_snapshots')/f'{stamp}.json';out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(dict(created_utc=stamp,git_commit=revision(),cache_namespace=str(cache),
        binary_sha256=binary_sha,source_sha256=file_hash(__import__('os').environ['SIM_SOURCE']),
        cache_source_version=sim.SIM_VERSION,entries=entries,l1_dataset_sha256=digest(items),
        l1_item_cache_files=referenced,
        note='Cache snapshot only: additional pilot/partial L2 entries are not benchmark membership or completion evidence.'),indent=2)+'\n')
    print(json.dumps(dict(manifest=str(out),cache_files=len(entries),l1_references=len(referenced))))


if __name__=='__main__':
    main()
