#!/usr/bin/env python3
"""Prepare blind two-rater audit; analyze only actual, complete human labels."""
import argparse
import json
import sys
from pathlib import Path
import pandas as pd
from sklearn.metrics import cohen_kappa_score
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from oranllm.stats import wilson,mcnemar_p,holm,paired_bayes,stratified_bootstrap
from oranllm.provenance import file_hash,digest
from oranllm.llm import load_registry


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--analyze', action='store_true')
    ap.add_argument('--results',help='Optional identified L0 results directory for conservative filtered sensitivity tables')
    args=ap.parse_args()
    root=Path('data/phase1/audit')
    root.mkdir(parents=True,exist_ok=True)
    if not args.analyze:
        df=pd.read_json('data/phase1/l0_subset.jsonl',lines=True)
        audit=pd.concat([g.sample(40,random_state=1234) for _,g in df.groupby('difficulty')]).sort_values('qid')
        audit.to_json(root/'items.jsonl',orient='records',lines=True)
        blank=audit[['qid']].assign(verdict='',correct_option='',evidence='',notes='')
        for r in (1,2):
            p=root/f'rater{r}.csv'
            if not p.exists():
                blank.to_csv(p,index=False)
        (root/'manifest.json').write_text(json.dumps(dict(n=120,seed=1234,source_sha256=file_hash('data/phase1/l0_subset.jsonl'),
                                                        items_sha256=file_hash(root/'items.jsonl')),indent=2))
        return
    a=pd.read_csv(root/'rater1.csv').fillna('')
    b=pd.read_csv(root/'rater2.csv').fillna('')
    ids=pd.read_json(root/'items.jsonl',lines=True).qid.tolist()
    for df in (a,b):
        if df.qid.duplicated().any() or set(df.qid)!=set(ids) or not df.verdict.isin(['correct','wrong','ambiguous']).all():
            raise ValueError('120 unique, complete actual human annotations required for each rater')
        if not df.evidence.astype(str).str.strip().str.len().ge(5).all():
            raise ValueError('Each human verdict requires supporting evidence')
        df.set_index('qid',inplace=True)
    a,b=a.loc[ids],b.loc[ids]
    flag=(a.verdict!='correct') | (b.verdict!='correct')
    out=dict(n=len(ids),flagged_qids=a.index[flag].tolist(),flagged_rate=float(flag.mean()),
             flagged_wilson=wilson(int(flag.sum()),len(ids)),
             agreement=float((a.verdict==b.verdict).mean()),kappa=cohen_kappa_score(a.verdict,b.verdict),
             policy='conservative union; disagreements require adjudication; unaudited items retained')
    out['rater_rates']={}
    for name,df in [('rater1',a),('rater2',b)]:
        out['rater_rates'][name]={verdict:dict(n=int((df.verdict==verdict).sum()),
                     rate=float((df.verdict==verdict).mean()),ci95=wilson(int((df.verdict==verdict).sum()),len(ids)))
                     for verdict in ('correct','wrong','ambiguous')}
    disagreements=a.index[a.verdict!=b.verdict].tolist()
    out['disagreement_qids']=disagreements
    adjudication=root/'adjudication.csv'
    if not adjudication.exists():
        pd.DataFrame(dict(qid=disagreements,verdict='',correct_option='',evidence='',notes='')).to_csv(adjudication,index=False)
    if args.results:
        flagged=set(out['flagged_qids']); tables=[]; runs={}
        dataset=[json.loads(s) for s in Path('data/phase1/l0_subset.jsonl').read_text().splitlines()]
        expected_ids={r['qid'] for r in dataset}
        retained_ids=[r['qid'] for r in dataset if r['qid'] not in flagged]
        strata={r['qid']:str(r['difficulty']) for r in dataset}
        for path in sorted(Path(args.results).glob('*.jsonl')):
            meta=json.loads(Path(str(path)+'.meta.json').read_text())
            if meta['identity']['dataset_sha256']!=digest(dataset):
                raise ValueError('Audit and evaluated dataset identity mismatch')
            records=[json.loads(s) for s in path.read_text().splitlines() if s.strip()]
            if len(records)!=len(expected_ids) or {r['qid'] for r in records}!=expected_ids:
                raise ValueError('Complete unique L0 results required for audit sensitivity analysis')
            retained=[r for r in records if r['qid'] not in flagged]
            runs[path.stem]={r['qid']:r for r in retained}
            if not retained:
                continue
            n=sum(bool(r['correct']) for r in retained)
            lo,hi=wilson(n,len(retained))
            tables.append(dict(model=path.stem,n=len(retained),correct=n,accuracy=n/len(retained),
                               wilson_low=lo,wilson_high=hi,dataset_identity=meta['identity']['dataset_sha256']))
        pd.DataFrame(tables).to_csv(root/'conservative_filtered_results.csv',index=False)
        pairs=[]
        for ft,spec in load_registry().items():
            base=spec.get('base')
            if ft not in runs or base not in runs:
                continue
            first=[bool(runs[base][i]['correct']) for i in retained_ids]
            second=[bool(runs[ft][i]['correct']) for i in retained_ids]
            p,b,c=mcnemar_p(first,second)
            differences=[int(y)-int(x) for x,y in zip(first,second)]
            pairs.append(dict(ft=ft,base=base,n=len(retained_ids),delta=sum(differences)/len(differences),
                              ft_only=b,base_only=c,p=p,paired_credible_ci95=paired_bayes(first,second),
                              bootstrap_ci95=stratified_bootstrap(differences,[strata[i] for i in retained_ids])))
        adjusted=holm([r['p'] for r in pairs]+[1.]*(6-len(pairs)))
        for row,p in zip(pairs,adjusted):
            row['holm_p']=p
        pd.DataFrame(pairs).to_csv(root/'conservative_filtered_pairs.csv',index=False)
    (root/'analysis.json').write_text(json.dumps(out,indent=2))


if __name__=='__main__':
    main()
