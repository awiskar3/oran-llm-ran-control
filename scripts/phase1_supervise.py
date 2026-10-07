#!/usr/bin/env python3
"""Bounded recovery of authorized local runs; never certify research completion."""
import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import psutil

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oranllm.provenance import experiment_lock,file_hash,digest
from phase1_execute import environment

STAGES=('evaluate-l1','public-l1','controls-l1','evaluate-l2','public-l2','controls-l2','stress','efficiency')
GEN_ARGS=['src/level2_generate.py','--phase1','--per-env','60','--max-seed','500',
          '--n-random','30','--batch','4','--workers','4','--out','data/phase1/l2_v2.jsonl']


def owned_job(args):
    """Match only exact authorized entry points, not shells containing text."""
    names=[Path(arg).name for arg in args]
    if 'level2_generate.py' in names:
        return 'generate-l2'
    if 'phase1_postprocess.py' in names:
        return 'postprocess'
    if 'phase1_execute.py' in names and '--stage' in args:
        index=args.index('--stage')+1
        return args[index] if index<len(args) and args[index] in STAGES else None
    return None


def workers():
    found={}
    for process in psutil.process_iter():
        try:
            if Path(process.cwd()).resolve()!=ROOT:
                continue
            job=owned_job(process.cmdline())
            if job and process.status()!=psutil.STATUS_ZOMBIE:
                found.setdefault(job,[]).append(process.pid)
        except psutil.Error:
            continue
    return found


def complete(job):
    if job=='generate-l2':
        path=ROOT/'data/phase1/l2_v2.jsonl'
        rows=[json.loads(s) for s in path.read_text().splitlines() if s.strip()] if path.exists() else []
        # Other stage validators still check scientific feasibility and identity.
        return len(rows)==240 and len({r['id'] for r in rows})==240
    if job=='postprocess':
        path=ROOT/'reports/phase1/postprocess_validation.json'
        return path.exists() and json.loads(path.read_text()).get('available_experiment_checks_passed') is True
    return (ROOT/'reports/phase1/runtime'/f'{job}.complete.json').exists()


def check_sources(expected):
    branch=subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()
    if branch!='phase1-benchmark':
        raise RuntimeError('Recovery is authorized only in phase1-benchmark')
    changed=[name for name,sha in expected.items() if file_hash(ROOT/name)!=sha]
    if changed:
        raise RuntimeError('Frozen recovery source mismatch: '+str(changed))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--hours',type=int,default=168)
    parser.add_argument('--max-restarts',type=int,default=3);args=parser.parse_args()
    if not 1<=args.hours<=168 or not 0<=args.max_restarts<=3:
        raise ValueError('At most seven days and three recoveries per job')
    os.chdir(ROOT);runtime=ROOT/'reports/phase1/runtime';runtime.mkdir(parents=True,exist_ok=True)
    state_path=runtime/'supervisor_state.json';events=runtime/'supervisor_events.jsonl'
    sources={str(p.relative_to(ROOT)):file_hash(p) for directory in ('src','scripts','sim','configs')
             for p in (ROOT/directory).rglob('*') if p.is_file() and p.suffix in ('.py','.cc','.yaml','.jinja')}
    # Resume only the exact source snapshot; retry budgets survive supervisor restarts.
    state=json.loads(state_path.read_text()) if state_path.exists() else dict(sources=sources,restarts={},blocked={})
    if state['sources']!=sources:
        raise RuntimeError('Supervisor snapshot changed; inspect and version its state before recovery')
    def record(kind,**details):
        with events.open('a') as stream:
            stream.write(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),kind=kind,**details))+'\n')
        temporary=state_path.with_suffix('.tmp');temporary.write_text(json.dumps(state,indent=2)+'\n');temporary.replace(state_path)
        print(kind,details,flush=True)
    with experiment_lock(runtime/'supervisor'):
        check_sources(state['sources']);record('start',source_identity=digest(sources))
        # A temporary PID-bound idle guard; no persistent system settings.
        guard=subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(os.getpid())])
        children={};deadline=time.monotonic()+args.hours*3600
        try:
            while time.monotonic()<deadline:
                check_sources(state['sources']);live=workers();finished=[]
                for job in ('generate-l2',*STAGES,'postprocess'):
                    child=children.get(job)
                    if child and child.poll() is not None:
                        record('child_exit',job=job,pid=child.pid,exit_code=child.returncode)
                        del children[job]
                    if complete(job):
                        finished.append(job);continue
                    if job in live or job in children or job in state['blocked']:
                        continue
                    count=state['restarts'].get(job,0)
                    if count>=args.max_restarts:
                        state['blocked'][job]='Recovery budget exhausted; diagnosis required'
                        record('blocked',job=job);continue
                    command=[str(ROOT/'.venv/bin/python')]
                    command+=(GEN_ARGS if job=='generate-l2' else ['scripts/phase1_postprocess.py','--wait']
                              if job=='postprocess' else ['scripts/phase1_execute.py','--stage',job,'--wait'])
                    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
                    log=runtime/f'{stamp}_supervisor_{job}.log'
                    with log.open('w') as stream:
                        child=subprocess.Popen(command,cwd=ROOT,env=environment(),stdout=stream,stderr=subprocess.STDOUT)
                    children[job]=child;state['restarts'][job]=count+1
                    record('restart',job=job,pid=child.pid,attempt=count+1,command=command,log=str(log))
                if len(finished)==len(STAGES)+2:
                    record('available_jobs_finished',note='Final agent review and human/external requirements remain; no completion claim or remote write.')
                    return
                time.sleep(30)
            record('observer_deadline',note='Running experiment children are left intact; no completion claim.')
        finally:
            # Stop only the guard this supervisor created; leave experiments intact.
            guard.terminate();guard.wait()


if __name__=='__main__':
    main()
