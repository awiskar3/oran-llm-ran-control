#!/usr/bin/env python3
"""Paired retained L0 serving-format diagnostic, separate from domain effects."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import stats
from oranllm.provenance import digest,file_hash


def main():
    items=[json.loads(s) for s in Path('data/phase1/l0_subset.jsonl').read_text().splitlines()]
    ids=[r['qid'] for r in items];strata=[r['difficulty'] for r in items];rows=[];sources={}
    for key,old,new in [('llama3.2-1b-tele','l0_v3','l0_v4'),('gemma2-2b-tele','l0_v3','l0_v4'),
                        ('tele-llama3-8b','l0_controls','l0_controls_v4')]:
        paths=[Path(f'results/phase1/{directory}/{key}.jsonl') for directory in (old,new)]
        metas=[json.loads(Path(str(p)+'.meta.json').read_text())['identity'] for p in paths]
        for field in ('dataset_sha256','prompt_sha256','artifact_sha256','max_tokens','context','temperature','seed','parser'):
            if metas[0][field]!=metas[1][field]:
                raise ValueError('Unmatched serving diagnostic: '+field)
        if metas[0]['dataset_sha256']!=digest(items):
            raise ValueError('Diagnostic dataset identity mismatch')
        serving=[{k:v for k,v in m['serving'].items() if k!='chat_template_file_sha256'} for m in metas]
        if serving[0]!=serving[1]:
            raise ValueError('Unmatched server configuration')
        aligned=[]
        for path in paths:
            records=[json.loads(s) for s in path.read_text().splitlines()]
            if len(records)!=len(ids) or {r['qid'] for r in records}!=set(ids):
                raise ValueError('Complete unique diagnostic answers required')
            lookup={r['qid']:r for r in records};aligned.append([lookup[i] for i in ids])
            sources[str(path)]=file_hash(path)
            sources[str(path)+'.meta.json']=file_hash(str(path)+'.meta.json')
        a,b=aligned;aa=[r['correct'] for r in a];bb=[r['correct'] for r in b]
        p,native_only,fallback_only=stats.mcnemar_p(aa,bb)
        rows.append(dict(model=key,n=len(ids),fallback_accuracy=float(np.mean(aa)),native_accuracy=float(np.mean(bb)),
            delta=float(np.mean(bb)-np.mean(aa)),fallback_invalid=float(np.mean([r['pred'] is None for r in a])),
            native_invalid=float(np.mean([r['pred'] is None for r in b])),native_only=native_only,fallback_only=fallback_only,
            p=p,paired_credible_ci95=stats.paired_bayes(aa,bb),
            stratified_bootstrap_ci95=stats.stratified_bootstrap(np.asarray(bb,dtype=float)-np.asarray(aa,dtype=float),strata)))
    for row,adjusted in zip(rows,stats.holm([r['p'] for r in rows])):
        row['holm_three_format_comparisons_p']=adjusted
    root=Path('reports/phase1');pd.DataFrame(rows).to_csv(root/'l0_template_effect.csv',index=False)
    (root/'l0_template_effect.json').write_text(json.dumps(dict(models=rows,source_sha256=sources,
        comparison_family='Three diagnostic serving-format contrasts, separate from six primary domain pairs',
        note='Upstream native-format correction was chosen before scores; host runtime load is not controlled across these retained runs.'),indent=2)+'\n')
    (root/'l0_template_effect.md').write_text('# L0 serving-format diagnostic\n\n'
        'Paired fallback versus documented native format on the same items, weights, task text, parser, decoding, cap and server binary/configuration. Three diagnostic contrasts form their own Holm family. Host runtime load differs; request latency is not a causal efficiency contrast. The correction followed source evidence, not scores.\n\n'+pd.DataFrame(rows).to_markdown(index=False)+'\n')


if __name__=='__main__':
    main()
