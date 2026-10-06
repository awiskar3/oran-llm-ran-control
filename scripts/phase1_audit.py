#!/usr/bin/env python3
"""Prepare blind two-rater audit; analyze only actual, complete human labels."""
import argparse
import json
import sys
from pathlib import Path
import pandas as pd
from sklearn.metrics import cohen_kappa_score
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from oranllm.stats import wilson
from oranllm.provenance import file_hash


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--analyze', action='store_true')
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
        df.set_index('qid',inplace=True)
    a,b=a.loc[ids],b.loc[ids]
    flag=(a.verdict!='correct') | (b.verdict!='correct')
    out=dict(n=len(ids),flagged_qids=a.index[flag].tolist(),flagged_rate=float(flag.mean()),
             flagged_wilson=wilson(int(flag.sum()),len(ids)),
             agreement=float((a.verdict==b.verdict).mean()),kappa=cohen_kappa_score(a.verdict,b.verdict),
             policy='conservative union; disagreements require adjudication; unaudited items retained')
    (root/'analysis.json').write_text(json.dumps(out,indent=2))


if __name__=='__main__':
    main()
