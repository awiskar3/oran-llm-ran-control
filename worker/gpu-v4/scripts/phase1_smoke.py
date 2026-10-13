#!/usr/bin/env python3
"""Small actual-simulator check of all classes before full generation."""
import itertools
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import sim,scenarios,kpm
from oranllm.provenance import file_hash


def main():
    design=list(itertools.product(scenarios.CLASSES,(2,3),(0,2),(0,1),(0,1)))
    ps=[scenarios.sample_v2(label,900000+i,cells,load,mix,severity) for i,(label,cells,load,mix,severity) in enumerate(design)]
    rows=[]
    def record(i,r):
        s=kpm.summary(r) if 'error' not in r else {}
        row=dict(design=design[i],params=ps[i],report=r,summary=s,
                 valid='error' not in r and kpm.symptoms_match(design[i][0],s))
        rows.append(row)
        print(design[i],row['valid'],s,flush=True)
    sim.run_many([scenarios.sim_params(p) for p in ps],workers=4,on_done=record)
    rows.sort(key=lambda r:r['params']['RngRun'])
    Path('reports/phase1/l1_corrected_smoke.json').write_text(json.dumps(dict(source_sha256=file_hash('src/oranllm/scenarios.py'),
                      simulator_source_sha256=file_hash('sim/oran-kpm-scenario-v2.cc'),items=rows),indent=2))


if __name__=='__main__':
    main()
