#!/usr/bin/env python3
"""Run distinct model/level/repeat streams; globally stop on any failure."""
import argparse
import concurrent.futures
import json
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out-dir',required=True)
    ap.add_argument('--streams',type=int,default=4)
    args=ap.parse_args()
    if not 1<=args.streams<=4: raise ValueError('one to four streams supported')
    out=Path(args.out_dir).resolve();out.mkdir(parents=True,exist_ok=True)
    if not out.is_relative_to(ROOT/'results/phase1') or 'smoke' in str(out):
        raise ValueError('new versioned Phase 1 results directory required')
    halt=out/'HALTED.json'
    if halt.exists(): raise RuntimeError('persistent halt marker; inspect failure before deliberate resume')
    models=[m['key'] for m in json.loads((ROOT/'configs/codex_v1/harness.json').read_text())['models']]
    commands=[[sys.executable,'scripts/phase1_codex_evaluate.py','--level',str(level),
        '--data',f'data/phase1/l{level}_v2.jsonl','--out-dir',str(out/f'repeat{repeat}'/f'l{level}'),
        '--models',model,'--halt-file',str(halt)]
        for repeat in range(1,4) for level in (1,2) for model in models]
    (out/'commands.json').write_text(json.dumps(dict(streams=args.streams,commands=commands),indent=2)+'\n')
    def run(pair):
        n,command=pair
        if halt.exists(): return 1
        with (out/f'stream{n}.txt').open('a') as log:
            result=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        if result.returncode and not halt.exists():
            halt.write_text(json.dumps(dict(stream=n,exit_code=result.returncode))+'\n')
        print(f'stream {n}: exit {result.returncode}',flush=True)
        return result.returncode
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.streams) as pool:
        codes=list(pool.map(run,enumerate(commands,1)))
    if any(codes): raise SystemExit(1)

if __name__=='__main__': main()
