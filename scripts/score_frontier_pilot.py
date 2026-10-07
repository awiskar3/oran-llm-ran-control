#!/usr/bin/env python3
"""Score the L1 frontier pilot: python scripts/score_frontier_pilot.py results/level1/frontier_pilot opus sonnet haiku"""
import json,sys,os,collections
d=sys.argv[1]; key=json.load(open(d+'/key.json'))
labs=['normal','congestion','coverage','interference','slice_imbalance']
for m in sys.argv[2:]:
    p=f'{d}/answers_{m}.json'
    if not os.path.exists(p): print(m,'missing'); continue
    a=json.load(open(p)); c=collections.Counter(); conf=collections.defaultdict(collections.Counter)
    for i,v in key.items():
        pr=a.get(i); conf[v['label']][pr]+=1
    acc=sum(conf[l][l] for l in labs)
    print(f"{m}: {acc}/40 = {acc/40:.3f}")
    print('  true\\pred '+' '.join(x[:5] for x in labs))
    for l in labs: print(f"  {l[:12]:12s}",' '.join(f"{conf[l][x]:5d}" for x in labs))
