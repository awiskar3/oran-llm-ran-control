#!/usr/bin/env python3
"""Validate controlled differences before reporting same-item answer flip rates."""
import argparse
import json
from pathlib import Path
from phase1_postprocess import ROOT,load,verify_result,verify_control_subset
from phase1_evaluate import prompt
from phase1_execute import CONTROL,control_reference
from oranllm.provenance import digest,file_hash
from oranllm.stats import wilson


def contrast(level,main,selected,reference,alternative,condition,require_reference_scoring=True):
    """Prompt and offload are controlled alternatives; other identity fields agree."""
    variant=int(condition[-1]) if condition.startswith('paraphrase') else 0
    verify_result(reference,main,level,require_scoring=require_reference_scoring)
    verify_result(alternative,selected,level,require_scoring=False)
    a_meta=json.loads(Path(str(reference)+'.meta.json').read_text())
    b_meta=json.loads(Path(str(alternative)+'.meta.json').read_text())
    a=a_meta['identity'];b=b_meta['identity']
    if a.get('prompt_sha256')!=digest([prompt(t,level) for t in main]) or b.get('prompt_sha256')!=digest([prompt(t,level,variant) for t in selected]):
        raise ValueError('Control prompt identity mismatch')
    if any(a_meta.get(k)!=b_meta.get(k) for k in ('host','machine')):
        raise ValueError('Unexpected cross-host control')
    shared_a={k:v for k,v in a.items() if k not in ('dataset_sha256','prompt_sha256')}
    shared_b={k:v for k,v in b.items() if k not in ('dataset_sha256','prompt_sha256')}
    shared_a['serving']=dict(shared_a.get('serving',{}))
    shared_b['serving']=dict(shared_b.get('serving',{}))
    if condition=='CPU-vs-Metal':
        if int(shared_a['serving']['ngl'])<=0 or int(shared_b['serving']['ngl'])!=0:
            raise ValueError('Expected CPU versus Metal offload control')
        shared_a['serving'].pop('ngl');shared_b['serving'].pop('ngl')
    if shared_a!=shared_b:
        raise ValueError('Uncontrolled experiment identity difference')
    lookup={r['id']:r for r in main}
    if len({r['id'] for r in selected})!=len(selected) or any(r!=lookup.get(r['id']) for r in selected):
        raise ValueError('Control is not a unique unchanged main-dataset subset')
    a_rows={r['id']:r for r in load(reference)};b_rows={r['id']:r for r in load(alternative)}
    def answer(row):
        return row.get('pred') if level==1 else (row.get('valid'),row.get('knobs'))
    ids=[r['id'] for r in selected]
    flips=sum(answer(a_rows[i])!=answer(b_rows[i]) for i in ids)
    raw_flips=sum(a_rows[i].get('raw')!=b_rows[i].get('raw') for i in ids)
    invalid=lambda r:r.get('pred') is None if level==1 else not r.get('valid')
    result=dict(condition=condition,n=len(ids),flips=flips,flip_rate=flips/len(ids),wilson95=wilson(flips,len(ids)),
        raw_text_flips=raw_flips,raw_text_flip_rate=raw_flips/len(ids),
        invalid_reference=sum(invalid(a_rows[i]) for i in ids)/len(ids),
        invalid_alternative=sum(invalid(b_rows[i]) for i in ids)/len(ids),
        reference_sha256=file_hash(reference),alternative_sha256=file_hash(alternative),
        reference_identity_sha256=a_meta['identity_sha256'],alternative_identity_sha256=b_meta['identity_sha256'],
        selected_dataset_sha256=digest(selected),
        semantics='Parsed-answer flips on identical items; L2 compares valid flag and parsed knobs, without new simulation or claims about changed success.')
    return result


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--level',type=int,choices=(1,2),required=True);args=ap.parse_args()
    level=args.level;items=load(ROOT/f'data/phase1/l{level}_v2.jsonl');small=verify_control_subset(level,items);rows=[]
    reference_dir=control_reference(level)
    separate=reference_dir != f'results/phase1/l{level}_v2'
    reference_items=small if separate else items
    for model in CONTROL.split(','):
        reference=ROOT/reference_dir/f'{model}.jsonl'
        for suffix,condition in [('repeat1','same-host-repeat1'),('repeat2','same-host-repeat2'),
                                 ('cpu','CPU-vs-Metal'),('paraphrase1','paraphrase1'),('paraphrase2','paraphrase2')]:
            selected=items if level==1 and suffix in ('repeat1','repeat2','cpu') else small
            alternative=ROOT/f'results/phase1/l{level}_{suffix}/{model}.jsonl'
            rows.append(dict(model=model,**contrast(level,reference_items,selected,reference,alternative,condition,
                require_reference_scoring=not separate)))
        selected=items if level==1 else small
        # Repeat1 is a full L1 run or a fixed L2 subset; compare its complete item set.
        a=ROOT/f'results/phase1/l{level}_repeat1/{model}.jsonl'
        b=ROOT/f'results/phase1/l{level}_repeat2/{model}.jsonl'
        rows.append(dict(model=model,**contrast(level,selected,selected,a,b,'repeat1-vs-repeat2',
                                                require_reference_scoring=False)))
    out=ROOT/f'reports/phase1/l{level}_flip_rates.json'
    out.write_text(json.dumps(rows,indent=2)+'\n')


if __name__=='__main__':
    main()
