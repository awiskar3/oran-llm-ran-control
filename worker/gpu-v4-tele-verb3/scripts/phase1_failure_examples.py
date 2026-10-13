#!/usr/bin/env python3
"""Deterministic error witnesses from identified results; no human annotations."""
import argparse
import collections
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import digest,file_hash


def examples(level,items,paths,allow_partial=False):
    idkey='qid' if level==0 else 'id';lookup={r[idkey]:r for r in items};models=[];skipped=[]
    for path in sorted(map(Path,paths)):
        meta=json.loads(Path(str(path)+'.meta.json').read_text())
        identity=meta['identity']
        if digest(identity)!=meta['identity_sha256'] or identity['dataset_sha256']!=digest(items):
            raise ValueError('Unmatched result identity: '+str(path))
        rows=[json.loads(s) for s in path.read_text().splitlines()]
        if len({r[idkey] for r in rows})!=len(rows) or {r[idkey] for r in rows}-set(lookup):
            raise ValueError('Duplicate/foreign failure-analysis IDs')
        complete=len(rows)==len(items) and not any(r.get('error') or (level==2 and
            ('success' not in r or r.get('sim_error'))) for r in rows)
        if not complete:
            if not allow_partial:
                raise ValueError('Complete results required: '+str(path))
            skipped.append(dict(model=path.stem,n_saved=len(rows),reason='Incomplete; excluded from witnesses/counts'))
            continue
        counts=collections.Counter();witnesses={}
        for row in sorted(rows,key=lambda r:str(r[idkey])):
            item=lookup[row[idkey]];valid=row.get('valid',row.get('pred') is not None)
            good=row['success'] if level==2 else row['correct']
            if good:
                continue
            category='invalid' if not valid else 'valid_incorrect'
            stratum=item['difficulty'] if level==0 else item['label'] if level==1 else (item['env_type'],item['intent']['family'])
            if level==2 and valid:
                category='intent_met_guard_violated' if row.get('met') and row.get('harm') else 'intent_unmet'
            counts[category]+=1;key=str((category,stratum))
            if key in witnesses:
                continue
            raw=row.get('raw','');reasoning=row.get('reasoning_text','') or ''
            witness=dict(item_id=row[idkey],category=category,stratum=stratum,
                reference_answer=item.get('answer',item.get('label')),prediction=row.get('pred'),
                finish_reason=row.get('finish_reason'),output_tokens=row.get('completion_tokens'),
                raw_excerpt=raw[:2000],raw_chars=len(raw),reasoning_excerpt=reasoning[:2000],reasoning_chars=len(reasoning))
            if level==1:
                witness.update(summary=item['summary'],severity=item['scenario']['_severity'])
            elif level==2:
                witness.update(intent=item['intent'],knobs=row['knobs'],valid=valid,
                    harm=row.get('harm'),value=row.get('value'),gain=row.get('gain'),
                    noop_value=item['noop']['value'],metric_best_reference=item['oracle']['best_value'])
            witnesses[key]=witness
        models.append(dict(model=path.stem,n=len(rows),complete=True,error_counts=counts,
            witnesses=list(witnesses.values()),result_sha256=file_hash(path),identity_sha256=meta['identity_sha256']))
    return dict(level=level,dataset_sha256=digest(items),models=models,skipped_incomplete=skipped,
        selection='First lexicographic item ID per error category and stratum. Examples are illustrative; category counts use all completed records.',
        limitation='Automated extraction of observed errors, not human annotation, causal explanation, or independent validation of gold labels.')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--level',type=int,choices=(0,1,2),required=True)
    ap.add_argument('--data',required=True);ap.add_argument('--results',nargs='+',required=True)
    ap.add_argument('--allow-partial',action='store_true');ap.add_argument('--out',required=True);args=ap.parse_args()
    items=[json.loads(s) for s in Path(args.data).read_text().splitlines()]
    paths=[p for directory in args.results for p in Path(directory).glob('*.jsonl')]
    if len({p.stem for p in paths})!=len(paths):
        raise ValueError('Duplicate model configurations across directories')
    result=examples(args.level,items,paths,args.allow_partial)
    out=Path(args.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
