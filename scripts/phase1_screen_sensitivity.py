#!/usr/bin/env python3
"""Uniform post-hoc L1 sensitivity to overlapping necessary symptom screens."""
import argparse
import collections
import json
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import kpm,scenarios,stats
from oranllm.provenance import digest,file_hash
from oranllm.llm import load_registry


def analyze(items,directory):
    excluded=[];selected=[]
    for item in items:
        matches=[c for c in scenarios.CLASSES if kpm.symptoms_match(c,item['summary'])]
        if matches==[item['label']]:
            selected.append(item)
        else:
            excluded.append(dict(id=item['id'],label=item['label'],matching_screens=matches))
    ids=[r['id'] for r in selected];truth=[r['label'] for r in selected]
    counts=collections.Counter(truth);n=len(ids)
    if set(counts)!=set(scenarios.CLASSES):
        raise ValueError('Sensitivity loses an entire class')
    weights=np.array([n/(len(scenarios.CLASSES)*counts[label]) for label in truth])
    strata=[str((r['label'],r['scenario']['gNbNum'])) for r in selected]
    models={};protocols={};rows=[];incomplete=[]
    fullids={r['id'] for r in items}
    for path in sorted(Path(directory).glob('*.jsonl')):
        meta=json.loads(Path(str(path)+'.meta.json').read_text())
        if digest(meta['identity'])!=meta['identity_sha256'] or meta['identity']['dataset_sha256']!=digest(items):
            raise ValueError('Sensitivity identity mismatch')
        records=[json.loads(s) for s in path.read_text().splitlines()]
        if len({r['id'] for r in records})!=len(records) or {r['id'] for r in records}-fullids:
            raise ValueError('Duplicate/foreign sensitivity IDs')
        if len(records)!=len(items):
            incomplete.append(path.stem);continue
        protocols[path.stem]={k:meta['identity'][k] for k in
            ('dataset_sha256','prompt_sha256','parser','max_tokens','context','temperature','seed')}
        lookup={r['id']:r for r in records};pred=[lookup[i]['pred'] for i in ids]
        metrics=stats.classification_metrics(truth,pred,list(scenarios.CLASSES))
        correct=np.array([lookup[i]['correct'] for i in ids],dtype=bool);models[path.stem]=correct
        rows.append(dict(model=path.stem,n=n,**metrics,result_sha256=file_hash(path)))
    pairs=[]
    for ft,spec in load_registry().items():
        base=spec.get('base')
        if not base:
            continue
        if ft not in models or base not in models:
            pairs.append(dict(ft=ft,base=base,complete=False,p=1));continue
        if protocols[base]!=protocols[ft]:
            raise ValueError('Incompatible paired sensitivity protocols')
        a,b=models[base],models[ft];difference=b.astype(float)-a.astype(float)
        p,ft_only,base_only=stats.mcnemar_p(a,b)
        pairs.append(dict(ft=ft,base=base,complete=True,n=n,
            balanced_accuracy_delta=float(np.mean(difference*weights)),
            balanced_accuracy_paired_bootstrap_ci95=stats.stratified_bootstrap(difference*weights,strata),
            accuracy_delta=float(np.mean(difference)),accuracy_p=p,ft_only=ft_only,base_only=base_only,p=p,
            accuracy_paired_credible_ci95=stats.paired_bayes(a,b)))
    for pair,p in zip(pairs,stats.holm([r['p'] for r in pairs])):
        pair['holm_sensitivity_family_p']=p
    return dict(source_dataset_sha256=digest(items),selection_source_sha256=file_hash(__file__),
        n=n,class_counts=counts,excluded=excluded,models=rows,pairs=pairs,incomplete_models=incomplete,
        bootstrap_replicates=10000,seed=1234,
        interpretation='Exploratory post-hoc screen-based sensitivity, not a redefinition of gold labels or primary scoring. '
          'Excluded cases are selected without model answers. The resulting subset is class-imbalanced: balanced-accuracy differences use class weights; McNemar tests accuracy differences only. No alternate answers receive extra credit.')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--data',default='data/phase1/l1_v2.jsonl')
    ap.add_argument('--results',default='results/phase1/l1_v2');ap.add_argument('--out',default='reports/phase1/l1_screen_sensitivity.json')
    args=ap.parse_args();items=[json.loads(s) for s in Path(args.data).read_text().splitlines()]
    result=analyze(items,args.results);out=Path(args.out);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
