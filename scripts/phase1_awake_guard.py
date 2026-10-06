#!/usr/bin/env python3
"""Temporary sleep inhibition only while this worktree's L2 generator exists."""
import subprocess
import time
from pathlib import Path
import psutil


def main():
    root=Path(__file__).resolve().parents[1]
    targets=[]
    for process in psutil.process_iter():
        try:
            if process.name().lower().startswith('python') and 'src/level2_generate.py' in process.cmdline() and Path(process.cwd())==root:
                targets.append(process)
        except psutil.Error:
            continue
    if len(targets)!=1:
        raise RuntimeError('Exactly one authorized L2 generator must exist in this worktree')
    print('Temporary idle-sleep guard for L2 generator PIDs',[p.pid for p in targets],flush=True)
    guard=subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(targets[0].pid)])
    try:
        while guard.poll() is None:
            time.sleep(30)
    finally:
        guard.terminate();guard.wait(timeout=10)
    print('Generator exited; temporary idle-sleep assertion released',flush=True)


if __name__=='__main__':
    main()
