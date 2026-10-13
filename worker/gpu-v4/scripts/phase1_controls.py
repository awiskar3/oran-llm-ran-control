#!/usr/bin/env python3
"""Create fixed stratified control subsets and analyze parsed answer flip rates."""
import argparse
import collections
import json
import random
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import digest,file_hash
from oranllm.stats import wilson


def load(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines()]


def subset(level,data,n=60):
    rows=load(data); groups=collections.defaultdict(list)
    for r in rows:
        key=(r['label'],r['scenario']['gNbNum']) if level==1 else (r['env_type'],r['intent']['family'])
        groups[key].append(r)
    rng=random.Random(1234)
    for group in groups.values():
        rng.shuffle(group)
    selected=[]
    while len(selected)<n:
        progressed=False
        for key in sorted(groups):
            if groups[key] and len(selected)<n:
                selected.append(groups[key].pop());progressed=True
        if not progressed:
            raise ValueError('insufficient unique control items')
    selected.sort(key=lambda r:r['id'])
    path=Path(f'data/phase1/l{level}_control60.jsonl')
    path.write_text(''.join(json.dumps(r)+'\n' for r in selected))
    Path(str(path)+'.manifest.json').write_text(json.dumps(dict(n=n,seed=1234,source_sha256=file_hash(data),
                       dataset_sha256=digest(selected),selection='round-robin strata with seeded shuffles'),indent=2))


def flips(level,reference,alternative,data):
    items=load(data);ids=[r['id'] for r in items]
    a={r['id']:r for r in load(reference)};b={r['id']:r for r in load(alternative)}
    if any(i not in a or i not in b for i in ids):
        raise ValueError('complete paired control results required')
    def answer(r):
        return r.get('pred') if level==1 else (r.get('valid'),r.get('knobs'))
    changed=[answer(a[i])!=answer(b[i]) for i in ids]
    return dict(n=len(ids),flips=sum(changed),flip_rate=sum(changed)/len(ids),wilson95=wilson(sum(changed),len(ids)),
                reference_sha256=file_hash(reference),alternative_sha256=file_hash(alternative),
                invalid_reference=sum(a[i].get('pred') is None if level==1 else not a[i].get('valid') for i in ids)/len(ids),
                invalid_alternative=sum(b[i].get('pred') is None if level==1 else not b[i].get('valid') for i in ids)/len(ids))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--level',type=int,choices=(1,2),required=True)
    ap.add_argument('--data',required=True);ap.add_argument('--reference');ap.add_argument('--alternative')
    args=ap.parse_args()
    if args.reference:
        print(json.dumps(flips(args.level,args.reference,args.alternative,args.data),indent=2))
    else:
        subset(args.level,args.data)


if __name__=='__main__':
    main()
