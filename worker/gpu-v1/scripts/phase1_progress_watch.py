#!/usr/bin/env python3
"""Append observational overnight checkpoints; never launch or certify runs."""
import argparse
import datetime
import json
import hashlib
import math
import time
from pathlib import Path
import psutil

ROOT=Path(__file__).resolve().parents[1]
SOURCE_SHA=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def written_rows(path):
    if not path.exists():
        return dict(written_rows=0,pending_last_line=False)
    data=path.read_bytes()
    return dict(written_rows=data.count(b'\n'),pending_last_line=bool(data and not data.endswith(b'\n')))


def checkpoint():
    datasets={p.name:written_rows(p) for p in (ROOT/'data/phase1').glob('*.jsonl')}
    results={str(p.relative_to(ROOT)):written_rows(p) for pattern in (
        'l0_v4/*.jsonl','l0_controls_v4/*.jsonl','l1_v2/*.jsonl','l2_v2/*.jsonl','stress_*/*.jsonl')
        for p in (ROOT/'results/phase1').glob(pattern)}
    workers=[]
    for process in psutil.process_iter():
        try:
            args=process.cmdline()
            if Path(process.cwd())==ROOT and any('phase1_' in a or 'level2_generate.py' in a or
                                                'ns3.48-oran-kpm' in a or 'llama-server' in a for a in args):
                workers.append(dict(pid=process.pid,command=args,started_unix=process.create_time()))
        except psutil.Error:
            continue
    return dict(checked_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),datasets=datasets,
        watcher_source_sha256=SOURCE_SHA,
        results=results,workers=workers,available_memory_bytes=psutil.virtual_memory().available,
        used_swap_bytes=psutil.swap_memory().used,
        completed_stage_markers=sorted(p.name for p in (ROOT/'reports/phase1/runtime').glob('*.complete.json')),
        semantics='Written newline-terminated row counts only; not JSON/schema validation, scientific results, or requirement completion. No runs are launched, restarted, or modified.')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--hours',type=float,default=12)
    parser.add_argument('--interval-seconds',type=float,default=300)
    args=parser.parse_args()
    if not math.isfinite(args.hours) or not 0<args.hours<=48 or not math.isfinite(args.interval_seconds) or args.interval_seconds<60:
        raise ValueError('Bounded positive duration and interval of at least 60 seconds required')
    path=ROOT/'reports/phase1/runtime/overnight_progress.jsonl';path.parent.mkdir(parents=True,exist_ok=True)
    deadline=time.monotonic()+args.hours*3600
    while True:
        record=checkpoint()
        with path.open('a') as stream:
            stream.write(json.dumps(record)+'\n')
        print(record['checked_utc'],{k:v['written_rows'] for k,v in record['datasets'].items()},flush=True)
        remaining=deadline-time.monotonic()
        if remaining<=0:
            break
        time.sleep(min(args.interval_seconds,remaining))


if __name__=='__main__':
    main()
