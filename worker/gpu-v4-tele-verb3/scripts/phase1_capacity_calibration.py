#!/usr/bin/env python3
"""Measure candidate healthy near-capacity configurations before freezing L1."""
import itertools
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import scenarios,sim,kpm
from oranllm.provenance import file_hash


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--final',action='store_true');args=ap.parse_args()
    design=list(itertools.product((2,3),(0,1,2) if args.final else (0,2),(0,1),(2,) if args.final else (0,1)))
    params=[]
    for index,(cells,load,mix,configuration) in enumerate(design):
        p=scenarios.sample_v2('normal',980000+index,cells,load,mix,1)
        p.update(bandwidthBand1=(8e6,10e6,10e6)[configuration],bandwidthBand2=(6e6,8e6,10e6)[configuration],
                 numerologyBwp1=1 if args.final else 0,numerologyBwp2=2 if args.final else 0)
        if args.final:
            p['RngRun']+=100
        params.append(p)
    rows=[]
    def record(index,report):
        summary=kpm.summary(report) if 'error' not in report else {}
        row=dict(design=design[index],params=params[index],report=report,summary=summary,
                 healthy='error' not in report and kpm.symptoms_match('normal',summary))
        rows.append(row)
        print(row['design'],row['healthy'],summary,flush=True)
    sim.run_many([scenarios.sim_params(p) for p in params],workers=4,on_done=record)
    rows.sort(key=lambda r:r['params']['RngRun'])
    Path('reports/phase1/l1_capacity_final.json' if args.final else 'reports/phase1/l1_capacity_calibration.json').write_text(json.dumps(dict(
        source_sha256=file_hash(__file__),sampler_sha256=file_hash('src/oranllm/scenarios.py'),items=rows),indent=2))


if __name__=='__main__':
    main()
