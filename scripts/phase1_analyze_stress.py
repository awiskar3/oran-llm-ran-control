#!/usr/bin/env python3
"""Operational false alarms and controlled multi-cause sensitivity analysis."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import digest
from oranllm.stats import wilson,classification_metrics
from oranllm.scenarios import CLASSES


def ratio(n,d):
    return n/d if d else None


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--split',choices=('prevalence','borderline','combined'),required=True)
    args=ap.parse_args();data=Path(f'data/phase1/l1_stress_{args.split}.jsonl')
    items=[json.loads(s) for s in data.read_text().splitlines()]
    lookup={r['id']:r for r in items};rows=[]
    for path in sorted(Path(f'results/phase1/stress_{args.split}').glob('*.jsonl')):
        meta=json.loads(Path(str(path)+'.meta.json').read_text())
        if meta['identity']['dataset_sha256']!=digest(items):
            raise ValueError('stress dataset identity mismatch')
        answers=[json.loads(s) for s in path.read_text().splitlines()]
        if len(answers)!=len(items) or {r['id'] for r in answers}!=set(lookup):
            raise ValueError('complete unique stress answers required')
        truth=[lookup[r['id']] for r in answers]
        row=dict(model=path.stem,n=len(answers),split=args.split,
                 exact_accuracy=float(np.mean([r['correct'] for r in answers])),
                 invalid=float(np.mean([r['pred'] is None for r in answers])))
        if args.split=='combined':
            tp=fp=fn=0
            for item,answer in zip(truth,answers):
                actual=set(item['labels']);predicted=set(answer['pred'] or [])
                tp+=len(actual&predicted);fp+=len(predicted-actual);fn+=len(actual-predicted)
            row.update(micro_precision=ratio(tp,tp+fp),micro_recall=ratio(tp,tp+fn),
                       micro_f1=ratio(2*tp,2*tp+fp+fn),
                       note='Controlled multi-cause prompt and JSON-array schema; separate from primary single-label L1.')
        else:
            row.update(classification_metrics([r['label'] for r in truth],[r['pred'] for r in answers],list(CLASSES)))
            if args.split=='prevalence':
                tp=fp=fn=tn=invalid_normal=0
                for item,answer in zip(truth,answers):
                    fault=item['label']!='normal'
                    pred=answer['pred'];alarm=pred is not None and pred!='normal'
                    tp+=int(fault and alarm);fp+=int(not fault and alarm)
                    fn+=int(fault and not alarm);tn+=int(not fault and not alarm)
                    invalid_normal+=int(not fault and pred is None)
                row.update(fault_precision=ratio(tp,tp+fp),fault_recall=ratio(tp,tp+fn),
                           fault_precision_ci95=wilson(tp,tp+fp) if tp+fp else None,
                           fault_recall_ci95=wilson(tp,tp+fn) if tp+fn else None,
                           false_alarm_rate=ratio(fp,fp+tn),false_alarm_ci95=wilson(fp,fp+tn),
                           invalid_normal_rate=ratio(invalid_normal,fp+tn),
                           policy='Invalid outputs are abstentions: misses on faults; reported separately on normal items.')
        rows.append(row)
    root=Path('reports/phase1');pd.DataFrame(rows).to_csv(root/f'l1_stress_{args.split}.csv',index=False)
    (root/f'l1_stress_{args.split}_analysis.json').write_text(json.dumps(dict(dataset_sha256=digest(items),models=rows),indent=2))


if __name__=='__main__':
    main()
