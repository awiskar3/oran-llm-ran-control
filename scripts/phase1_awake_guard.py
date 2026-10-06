#!/usr/bin/env python3
"""Temporary sleep inhibition while an owned generator or finalizer exists."""
import argparse
import subprocess
import time
from pathlib import Path
import psutil


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--target',choices=['generator','postprocess'],default='generator')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    script='src/level2_generate.py' if args.target=='generator' else 'scripts/phase1_postprocess.py'
    targets=[]
    for process in psutil.process_iter():
        try:
            if (process.name().lower().startswith('python') and
                any(argument in (script,str(root/script)) for argument in process.cmdline()) and
                Path(process.cwd())==root):
                targets.append(process)
        except psutil.Error:
            continue
    if len(targets)!=1:
        raise RuntimeError('Exactly one authorized '+args.target+' must exist in this worktree')
    print('Temporary idle-sleep guard for',args.target,'PIDs',[p.pid for p in targets],flush=True)
    guard=subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(targets[0].pid)])
    try:
        while guard.poll() is None:
            time.sleep(30)
    finally:
        guard.terminate();guard.wait(timeout=10)
    print('Target exited; temporary idle-sleep assertion released',flush=True)


if __name__=='__main__':
    main()
