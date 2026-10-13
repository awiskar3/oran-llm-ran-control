#!/usr/bin/env python3
"""Stop only this worktree's superseded simulator pilot; preserve cached evidence."""
import itertools
import json
from pathlib import Path
import psutil
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import scenarios,kpm


def main():
    for p in psutil.process_iter(['cmdline','cwd']):
        try:
            if 'scripts/phase1_smoke.py' in (p.info['cmdline'] or []) and p.info['cwd']==str(Path.cwd()):
                for child in p.children(recursive=True):
                    child.terminate()
                p.terminate()
        except (psutil.NoSuchProcess,psutil.AccessDenied):
            continue
    design=list(itertools.product(scenarios.CLASSES,(2,3),(0,2),(0,1),(0,1)))
    rows=[]
    for f in Path('data/phase1/sim_cache_corrected').glob('*.json'):
        r=json.loads(f.read_text());seed=r['params'].get('RngRun',0)
        if 900000<=seed<900000+len(design):
            d=design[seed-900000];s=kpm.summary(r)
            rows.append(dict(design=d,params=r['params'],summary=s,report=r,valid=kpm.symptoms_match(d[0],s)))
    rows.sort(key=lambda r:r['params']['RngRun'])
    Path('reports/phase1/l1_corrected_initial_pilot.json').write_text(json.dumps(dict(items=rows,complete=False,
        reason='Stopped after normal flow-capacity failure; shared traffic refined before main generation',sampler_commit='d6f00e7'),indent=2))


if __name__=='__main__':
    main()
