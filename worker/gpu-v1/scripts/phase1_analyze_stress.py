#!/usr/bin/env python3
"""Operational false alarms and controlled multi-cause sensitivity analysis."""
import argparse
import json
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import digest,file_hash,revision
from oranllm.stats import wilson,classification_metrics,classification_bootstrap
from oranllm.scenarios import CLASSES


def ratio(n,d):
    return n/d if d else None


def summarize(items,answers,split,model):
    lookup={r['id']:r for r in items}
    if not items or len(lookup)!=len(items) or len(answers)!=len(items) or {r['id'] for r in answers}!=set(lookup):
        raise ValueError('complete unique stress answers required')
    if any(r.get('error') for r in answers):
        raise ValueError('unresolved stress execution errors')
    truth=[lookup[r['id']] for r in answers]
    correct=[set(r['pred'] or [])==set(t['labels']) if split=='combined'
             else r['pred']==t['label'] for t,r in zip(truth,answers)]
    if any(bool(r['correct'])!=c for r,c in zip(answers,correct)):
        raise ValueError('stress correctness disagrees with frozen labels')
    row=dict(model=model,n=len(answers),split=split,
             exact_accuracy=ratio(sum(correct),len(correct)),
             exact_accuracy_ci95=wilson(sum(correct),len(correct)),
             invalid=ratio(sum(r['pred'] is None for r in answers),len(answers)))
    if split=='combined':
        tp=fp=fn=0
        for item,answer in zip(truth,answers):
            actual=set(item['labels']);predicted=set(answer['pred'] or [])
            tp+=len(actual&predicted);fp+=len(predicted-actual);fn+=len(actual-predicted)
        row.update(micro_precision=ratio(tp,tp+fp),micro_recall=ratio(tp,tp+fn),
                   micro_f1=ratio(2*tp,2*tp+fp+fn),
                   label_counts=dict(tp=tp,fp=fp,fn=fn),
                   note='Controlled multi-cause prompt and JSON-array schema; separate from primary single-label L1.')
    else:
        gold=[r['label'] for r in truth];predicted=[r['pred'] for r in answers]
        labels=[label for label in CLASSES if label in gold]
        # Preserve output-bias diagnostics over the entire allowed taxonomy,
        # but average recall/F1 only over classes represented in this split.
        row.update(classification_metrics(gold,predicted,list(CLASSES)))
        active=classification_metrics(gold,predicted,labels)
        intervals=classification_bootstrap(gold,predicted,labels,gold)
        row.update(balanced_accuracy=active['balanced_accuracy'],macro_f1=active['macro_f1'],
                   metric_labels=labels,**{key+'_ci95':value for key,value in intervals.items()})
        row['per_class']={}
        for label in CLASSES:
            selected=[c for item,c in zip(truth,correct) if item['label']==label]
            if selected:
                row['per_class'][label]=dict(n=len(selected),correct=sum(selected),
                    accuracy=ratio(sum(selected),len(selected)),wilson95=wilson(sum(selected),len(selected)))
        if split=='prevalence':
            tp=fp=fn=tn=invalid_normal=invalid_fault=0
            for item,answer in zip(truth,answers):
                fault=item['label']!='normal'
                pred=answer['pred'];alarm=pred is not None and pred!='normal'
                tp+=int(fault and alarm);fp+=int(not fault and alarm)
                fn+=int(fault and not alarm);tn+=int(not fault and not alarm)
                invalid_normal+=int(not fault and pred is None)
                invalid_fault+=int(fault and pred is None)
            valid_normal=fp+tn-invalid_normal
            row.update(fault_precision=ratio(tp,tp+fp),fault_recall=ratio(tp,tp+fn),
                       fault_precision_ci95=wilson(tp,tp+fp) if tp+fp else None,
                       fault_recall_ci95=wilson(tp,tp+fn) if tp+fn else None,
                       false_alarm_rate=ratio(fp,fp+tn),false_alarm_ci95=wilson(fp,fp+tn) if fp+tn else None,
                       invalid_normal_rate=ratio(invalid_normal,fp+tn),
                       invalid_fault_rate=ratio(invalid_fault,tp+fn),
                       valid_only_false_alarm_rate=ratio(fp,valid_normal),
                       detection_counts=dict(tp=tp,fp=fp,fn=fn,tn_including_abstentions=tn,
                                             invalid_normal=invalid_normal,invalid_fault=invalid_fault),
                       policy='Invalid outputs are abstentions: misses on faults; reported separately on normal items. Headline false-alarm denominator includes all normal items; valid-only rate also reported.')
    return row


def rendered_sensitivity(items,answers,model):
    """Uniform post-hoc diagnostic; never replace the original stress score."""
    from phase1_rendered_precision import reconstruct_report
    from oranllm import kpm
    retained=[item for item in items if kpm.symptoms_match(item['label'],
              kpm.summary(reconstruct_report(item['report'])))]
    ids={item['id'] for item in retained}
    return dict(retained_n=len(retained),excluded_ids=sorted(item['id'] for item in items if item['id'] not in ids),
        retained_dataset_sha256=digest(retained),
        score=summarize(retained,[answer for answer in answers if answer['id'] in ids],'borderline',model) if retained else None,
        policy='Post-hoc model-independent necessary-screen check on the exact displayed rounded table. Apply identical exclusions to every model. Original full-split scores remain primary; this is not a relabeling or human adjudication.')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--split',choices=('prevalence','borderline','combined'),required=True)
    args=ap.parse_args();data=Path(f'data/phase1/l1_stress_{args.split}.jsonl')
    items=[json.loads(s) for s in data.read_text().splitlines()]
    rows=[]
    for path in sorted(Path(f'results/phase1/stress_{args.split}').glob('*.jsonl')):
        meta=json.loads(Path(str(path)+'.meta.json').read_text())
        if digest(meta['identity'])!=meta['identity_sha256'] or meta['identity']['dataset_sha256']!=digest(items):
            raise ValueError('stress dataset identity mismatch')
        answers=[json.loads(s) for s in path.read_text().splitlines()]
        row=summarize(items,answers,args.split,path.stem)
        if args.split=='borderline':
            row['rendered_visibility_sensitivity']=rendered_sensitivity(items,answers,path.stem)
        rows.append(row)
    root=Path('reports/phase1');pd.DataFrame(rows).to_csv(root/f'l1_stress_{args.split}.csv',index=False)
    (root/f'l1_stress_{args.split}_analysis.json').write_text(json.dumps(dict(dataset_sha256=digest(items),models=rows,
        bootstrap_replicates=10000,bootstrap_seed=1234,git_commit=revision(),
        source_sha256={str(p):file_hash(p) for p in [Path(__file__),Path('scripts/phase1_rendered_precision.py'),
            Path('src/oranllm/kpm.py'),Path('src/oranllm/stats.py')]},
        input_files_sha256={str(p):file_hash(p) for p in
            [data,*sorted(Path(f'results/phase1/stress_{args.split}').glob('*.jsonl*'))]}),indent=2))


if __name__=='__main__':
    main()
