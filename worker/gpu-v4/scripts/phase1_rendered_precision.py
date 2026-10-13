#!/usr/bin/env python3
"""Audit information retained in the exact model-visible rounded KPM table."""
import argparse
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oranllm import kpm,scenarios,stats
from oranllm.provenance import digest,file_hash,revision
from level1_eval import tree_baseline


def reconstruct_report(report):
    lines=kpm.to_text(report).splitlines()
    keys=[k for k,_ in kpm.KPM_COLUMNS]
    if lines[1]!=' | '.join(h for _,h in kpm.KPM_COLUMNS):
        raise ValueError('Unexpected model-visible table schema')
    ues=[]
    for line in lines[2:]:
        values=[s.strip() for s in line.split('|')]
        if len(values)!=len(keys):
            raise ValueError('Malformed model-visible table row')
        ues.append({k:(v if k=='traffic' else None if v=='NA' else
            int(v) if k in ('cell_id','imsi') else float(v)) for k,v in zip(keys,values)})
    if len(ues)!=len(report['ues']):
        raise ValueError('Model-visible row count mismatch')
    return {'ues':ues}


def visibility_audit(items,expected):
    affected=[]
    for item in items:
        summary=kpm.summary(reconstruct_report(item['report']))
        if not kpm.symptoms_match(item['label'],summary):
            affected.append(dict(id=item['id'],label=item['label'],
                raw_screens=[c for c in scenarios.CLASSES if kpm.symptoms_match(c,item['summary'])],
                rendered_screens=[c for c in scenarios.CLASSES if kpm.symptoms_match(c,summary)]))
    return dict(n=len(items),expected_n=expected,complete=len(items)==expected,
        dataset_sha256=digest(items),rounded_necessary_screen_failures=affected,
        note='Necessary screens are not disjoint causal labels; these diagnostics do not alter labels or scoring.')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',default='data/phase1/l1_v2.jsonl')
    parser.add_argument('--out',default='reports/phase1/l1_rendered_precision.json');args=parser.parse_args()
    items=[json.loads(s) for s in Path(args.data).read_text().splitlines()]
    if len(items)!=600 or len({r['id'] for r in items})!=600:
        raise ValueError('Full unique 600-case main set required')
    rounded=[dict(id=item['id'],label=item['label'],summary=kpm.summary(reconstruct_report(item['report']))) for item in items]
    raw=tree_baseline(items);visible=tree_baseline(rounded)
    if raw.id.tolist()!=visible.id.tolist():
        raise ValueError('Unaligned reference predictions')
    models={name:stats.classification_metrics(frame.label.tolist(),frame.pred.tolist(),list(scenarios.CLASSES))
            for name,frame in [('full_precision_tree',raw),('rendered_precision_tree',visible)]}
    flips=int((raw.pred!=visible.pred).sum())
    audits={'main':visibility_audit(items,600)}
    for split,expected in [('prevalence',300),('borderline',96)]:
        path=Path(f'data/phase1/l1_stress_{split}.jsonl')
        if path.exists():
            audits[split]=visibility_audit([json.loads(s) for s in path.read_text().splitlines()],expected)
    result=dict(dataset_sha256=digest(items),n=600,git_commit=revision(),references=models,
        prediction_flips=flips,prediction_flip_wilson95=stats.wilson(flips,600),visibility=audits,
        source_sha256={p:file_hash(ROOT/p) for p in ['scripts/phase1_rendered_precision.py',
            'src/oranllm/kpm.py','src/level1_eval.py','scripts/phase1_evaluate.py']},
        method='Reconstruct exposed fields from the actual formatted table, without hidden simulator/configuration fields. Same fixed depth-4 tree and five-fold stratified CV seed 0 for both representations. Proxy aliases change column names, not values.',
        interpretation='An information-availability diagnostic, not a model comparison or quantization-equivalence result. Main labels, prompts, model scoring and primary reference are unchanged. Partial stress audits are not final dataset validation.')
    out=Path(args.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(references=models,prediction_flips=flips)))


if __name__=='__main__':
    main()
