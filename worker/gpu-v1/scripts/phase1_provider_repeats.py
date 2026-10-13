#!/usr/bin/env python3
"""Validate three real identified API runs; report mean/range without pooling N."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import digest,file_hash
from oranllm.stats import classification_metrics
from oranllm.scenarios import CLASSES


def summarize(level,items,paths):
    if len(paths)!=3 or len({str(Path(p).resolve()) for p in paths})!=3:
        raise ValueError('Three distinct repeat paths required')
    idkey='qid' if level==0 else 'id';ids={r[idkey] for r in items}
    identities=[];scores=[];hashes=[]
    for path in map(Path,paths):
        meta=json.loads(Path(str(path)+'.meta.json').read_text())
        identity=meta['identity']
        if digest(identity)!=meta['identity_sha256']:
            raise ValueError('Provider sidecar identity checksum mismatch')
        identities.append(meta['identity_sha256'])
        if identity['serving'].get('kind')!='external-api' or identity['dataset_sha256']!=digest(items):
            raise ValueError('Matching identified API dataset required')
        rows=[json.loads(s) for s in path.read_text().splitlines()]
        if len(rows)!=len(items) or {r[idkey] for r in rows}!=ids:
            raise ValueError('Complete unique API repeat answers required')
        if any(r.get('error') or (level==2 and ('success' not in r or r.get('sim_error'))) for r in rows):
            raise ValueError('Transport/simulation failures require resume, not task scoring')
        metric='success' if level==2 else 'correct'
        row=dict(success_or_accuracy=float(np.mean([r[metric] for r in rows])),
                 invalid_rate=float(np.mean([not r.get('valid',r.get('pred') is not None) for r in rows])),
                 mean_api_request_s=float(np.mean([r['latency_s'] for r in rows])),
                 missing_response_identity_n=sum(r.get('response_model_id') is None for r in rows),
                 returned_model_ids=sorted({r['response_model_id'] for r in rows if r.get('response_model_id')}))
        if level==1:
            truth={r['id']:r['label'] for r in items}
            m=classification_metrics([truth[r['id']] for r in rows],[r['pred'] for r in rows],list(CLASSES))
            row.update({k:m[k] for k in ('balanced_accuracy','macro_f1','kappa')})
        scores.append(row);hashes.append(file_hash(path))
    if len(set(identities))!=1:
        raise ValueError('Incompatible repeat experiment identities')
    if len(set(hashes))!=3:
        raise ValueError('Identical copied result files are not evidence of three API runs')
    columns=('success_or_accuracy','invalid_rate','mean_api_request_s')+(
        ('balanced_accuracy','macro_f1','kappa') if level==1 else ())
    summary={k:dict(mean=float(np.mean([r[k] for r in scores])),
                   minimum=min(r[k] for r in scores),maximum=max(r[k] for r in scores)) for k in columns}
    return dict(n_items_per_repeat=len(items),repeats=scores,summary=summary,
                identity_sha256=identities[0],source_sha256=dict(zip(map(str,paths),hashes)),
                api_cost_per_task=None,
                semantics='Three repeated API requests per item; mean/range across runs. Do not pool repeats as independent new items. API latency is not hardware-comparable; cost unmeasured.')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--level',type=int,choices=(0,1,2),required=True)
    ap.add_argument('--data',required=True);ap.add_argument('--results',nargs=3,required=True)
    ap.add_argument('--out',required=True);args=ap.parse_args()
    items=[json.loads(s) for s in Path(args.data).read_text().splitlines()]
    names=[{p.name for p in Path(d).glob('*.jsonl')} for d in args.results]
    if not names[0] or any(n!=names[0] for n in names[1:]):
        raise ValueError('Same nonempty model set required across three API runs')
    result={name[:-6]:summarize(args.level,items,[Path(d)/name for d in args.results]) for name in sorted(names[0])}
    out=Path(args.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
