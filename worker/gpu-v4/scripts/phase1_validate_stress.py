#!/usr/bin/env python3
"""Independently check stress quotas, boundary evidence and counterfactuals."""
import argparse
import collections
import json
import math
from pathlib import Path
from phase1_postprocess import ROOT,load
from phase1_stress import margin
from oranllm import kpm,scenarios
from oranllm.provenance import digest,file_hash


def validate(rows,split,smoke=False,attempts=100):
    faults=[c for c in scenarios.CLASSES if c!='normal']
    indices=([0,270,271,272,273] if split=='prevalence' else list(range(4 if split=='borderline' else 2))) if smoke else list(range({'prevalence':300,'borderline':96,'combined':60}[split]))
    expected_ids={f'stress-{split}-{i}' for i in indices}
    errors=[];overlaps=[];attachment_changes=[]
    if len(rows)!=len(indices) or {r['id'] for r in rows}!=expected_ids:
        errors.append('incomplete, duplicate or foreign stress items')
    if len({r['seed'] for r in rows})!=len(rows):
        errors.append('duplicate stress seeds')
    for r in rows:
        tid=r['id'];i=int(tid.rsplit('-',1)[1]);p=r['scenario'];s=kpm.summary(r['report'])
        label='normal' if split=='prevalence' and i<270 else faults[i%4]
        low=5000000+('prevalence','borderline','combined').index(split)*100000+i*attempts
        if r['split']!=split or r['seed']!=p['RngRun'] or not low<=r['seed']<low+attempts:
            errors.append('inconsistent split/seed: '+tid)
        if digest(s)!=digest(r['summary']):
            errors.append('inconsistent saved KPM summary: '+tid)
        if p.get('ns3::NrUeRrc::BwpSwitchHysteresis')!=1000:
            errors.append('incorrect carrier routing: '+tid)
        if s['n_ues']!=p['gNbNum']*p['ueNumPergNb']:
            errors.append('observed UE-count mismatch: '+tid)
        if s['n_cells']!=p['gNbNum']:
            attachment_changes.append(dict(id=tid,configured_cells=p['gNbNum'],observed_cells=s['n_cells']))
        if split=='combined':
            if r['label'] is not None or sorted(r['labels'])!=['congestion','coverage'] or not kpm.symptoms_match('coverage',s):
                errors.append('incorrect combined mechanism/visibility: '+tid)
            expected={'radio_fixed':'congestion','capacity_fixed':'coverage','both_fixed':'normal'}
            if set(r['counterfactuals'])!=set(expected):
                errors.append('missing counterfactuals: '+tid)
            for name,cause in expected.items():
                cf=r['counterfactuals'].get(name)
                if not cf or cf.get('expected')!=cause or not cf.get('visible') or not kpm.symptoms_match(cause,kpm.summary(cf['report'])):
                    errors.append('invalid counterfactual '+name+': '+tid)
        else:
            if r['label']!=label or r['labels']!=[label] or not kpm.symptoms_match(label,s):
                errors.append('incorrect class or invisible symptoms: '+tid)
            matches=[c for c in scenarios.CLASSES if kpm.symptoms_match(c,s)]
            if matches!=[label]:
                overlaps.append(dict(id=tid,label=label,matching_screens=matches))
            if split=='borderline':
                value=margin(label,s)
                if not math.isfinite(value) or not 0<=value<=.25 or r['margin']!=value:
                    errors.append('invalid boundary margin: '+tid)
                proposals=r.get('boundary_search',[])
                if not proposals or digest(proposals[-1]['summary'])!=digest(s) or not proposals[-1]['visible']:
                    errors.append('missing accepted boundary-search evidence: '+tid)
    return dict(n=len(rows),expected_n=len(indices),complete=not errors,errors=errors,
        dataset_sha256=digest(rows),class_counts=dict(collections.Counter(r['label'] or 'combined' for r in rows)),
        symptom_screen_overlaps=overlaps,attachment_count_changes=attachment_changes,
        note='Visibility screens need not be mutually exclusive gold mechanisms. Counterfactual removal checks support the controlled combined mechanism; they are not independent human labels. Unlike main L1, stress selection does not condition on observed cell count; strongest-cell attachment changes are recorded rather than silently discarded.')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--split',choices=('prevalence','borderline','combined'),required=True)
    ap.add_argument('--data',type=Path);ap.add_argument('--out',type=Path);args=ap.parse_args()
    path=args.data or ROOT/f'data/phase1/l1_stress_{args.split}.jsonl'
    generation=json.loads(Path(str(path)+'.generation.json').read_text())
    if generation['split']!=args.split or generation['stress_source']!=file_hash(ROOT/'scripts/phase1_stress.py') or generation['sampler']!=file_hash(ROOT/'src/oranllm/scenarios.py'):
        raise ValueError('Stress generation source identity mismatch')
    report=validate(load(path),args.split,generation['smoke'],generation['attempts'])
    from oranllm import sim
    if generation['simulator']!=file_hash(sim.binary()):
        raise ValueError('Stress simulator identity mismatch')
    report['generation_identity']=generation
    out=args.out or ROOT/f'reports/phase1/l1_stress_{args.split}_validation.json'
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(n=report['n'],complete=report['complete'],errors=report['errors']),indent=2))
    if report['errors']:
        raise ValueError('Stress dataset failed independent validation')


if __name__=='__main__':
    main()
