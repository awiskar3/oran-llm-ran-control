#!/usr/bin/env python3
"""Snapshot immutable cache provenance; reject unexplained current namespace keys."""
import datetime
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import sim,scenarios,kpm,intents
from oranllm.provenance import file_hash,digest,revision


def expected_key(params,binary_sha256):
    blob=json.dumps(sim._canon(params),sort_keys=True)+sim.SIM_VERSION+binary_sha256
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def verify_l2_evidence(task,report_for):
    """Recompute accepted-task evidence from the actual cached simulations."""
    from level2_generate import shift_start
    baseline=report_for({**task['env'],**task['knobs']})
    scientific=lambda report:{k:v for k,v in report.items() if k!='duration_sec'}
    if digest(scientific(baseline))!=digest(scientific(task['noop']['report'])):
        raise ValueError('L2 no-op report/cache mismatch: '+task['id'])
    intent=task['intent']
    if (digest(kpm.summary(baseline))!=digest(task['noop']['summary']) or
        intents.value(intent,baseline)!=task['noop']['value']):
        raise ValueError('L2 no-op measurement/cache mismatch: '+task['id'])
    probes=[report_for({**shift_start(task['env'],ms),**task['knobs']}) for ms in intents.NOISE_SHIFTS_MS]
    if (task['noise']['shifts_ms']!=intents.NOISE_SHIFTS_MS or
        [intents.value(intent,p) for p in probes]!=task['noise']['probe_values'] or
        intents.noise(intent['family'],baseline,probes)!=task['noise']['margin']):
        raise ValueError('L2 noise evidence/cache mismatch: '+task['id'])
    for candidate in task['candidates']:
        report=report_for({**task['env'],**candidate['knobs']})
        value=intents.value(intent,report);harm=intents.harm(intent,report,baseline)
        expected=dict(value=value,meets=intents.meets(intent,value),harm=harm,
            success=intents.meets(intent,value) and not harm,
            robust=intents.robust_meets(intent,report,task['noise']['margin']) and not harm,
            summary=kpm.summary(report))
        if candidate.get('error') or digest(expected)!=digest({k:candidate.get(k) for k in expected}):
            raise ValueError('L2 candidate evidence/cache mismatch: '+task['id'])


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
    l2_path=Path('data/phase1/l2_v2.jsonl');l2_items=[];l2_references={}
    if l2_path.exists():
        l2_items=[json.loads(s) for s in l2_path.read_text().splitlines()]
        for task in l2_items:
            membership=[]
            def report_for(params):
                name=expected_key(params,binary_sha)+'.json'
                if name not in entries:
                    raise ValueError('Missing cache evidence for L2 task: '+task['id'])
                membership.append(name)
                return json.loads((cache/name).read_text())
            verify_l2_evidence(task,report_for)
            l2_references[task['id']]=membership
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out=Path('reports/phase1/cache_snapshots')/f'{stamp}.json';out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(dict(created_utc=stamp,git_commit=revision(),cache_namespace=str(cache),
        binary_sha256=binary_sha,source_sha256=file_hash(__import__('os').environ['SIM_SOURCE']),
        cache_source_version=sim.SIM_VERSION,entries=entries,l1_dataset_sha256=digest(items),
        l1_item_cache_files=referenced,
        l2_dataset_sha256=digest(l2_items) if l2_items else None,l2_n=len(l2_items),
        l2_expected_n=240,l2_complete=len(l2_items)==240,
        l2_item_cache_files=l2_references,l2_evidence_recomputed=True if l2_items else None,
        cache_manifest_source_sha256=file_hash(__file__),
        note='Cache snapshot only. L2 membership describes accepted rows at snapshot time, not completion of the 240-item dataset. Unreferenced pilot and partial-search entries are not benchmark membership.'),indent=2)+'\n')
    print(json.dumps(dict(manifest=str(out),cache_files=len(entries),l1_references=len(referenced))))


if __name__=='__main__':
    main()
