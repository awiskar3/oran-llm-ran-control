#!/usr/bin/env python3
"""Observe steady-state benchmark task latency, including uncached L2 simulation."""
import argparse
import json
import os
import sys
import time
import subprocess
import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import sim
from oranllm.llm import LocalModel
from oranllm.provenance import bind,experiment_lock,file_hash
from phase1_evaluate import registry,prompt
from phase1_controls import subset,load
from level0_eval import parse_answer as parse_l0
from level1_eval import parse_reply
from level2_eval import parse_answer,score_row
ROOT=Path(__file__).resolve().parents[1]


def measurement_cache(tier,model):
    # use_cache=False still writes a report in sim.run; isolate those fresh
    # timings so they cannot replace hashed generation/scoring evidence.
    namespace=ROOT/'data/phase1/sim_cache_task_latency'/tier/model
    os.environ['SIM_CACHE_DIR']=str(namespace)
    sim.CACHE_DIR=str(namespace)
    return namespace


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--level',type=int,choices=(0,1,2),required=True)
    ap.add_argument('--models',required=True);ap.add_argument('--tier',required=True,
                      choices=('Apple-Metal-single-stream','Apple-CPU-single-stream'))
    args=ap.parse_args()
    if (int(os.environ.get('LLM_NGL','0'))>0)!=(args.tier=='Apple-Metal-single-stream'):
        raise ValueError('Tier and offload disagree')
    if args.level==0:
        all_items=load('data/phase1/l0_subset.jsonl');data=all_items[::max(1,len(all_items)//20)][:20]
    else:
        path=Path(f'data/phase1/l{args.level}_control60.jsonl')
        if not path.exists():
            subset(args.level,f'data/phase1/l{args.level}_v2.jsonl')
        data=load(path)[::3][:20]
    ctx=2048 if args.level==0 else 8192;budget=(8,128,1024)[args.level]
    specs=registry();root=Path('results/phase1/task_latency')/args.tier/f'l{args.level}'
    root.mkdir(parents=True,exist_ok=True)
    for key in args.models.split(','):
        path=root/f'{key}.jsonl';spec=specs[key]
        if args.level==2:
            measurement_cache(args.tier,key)
        with experiment_lock(path):
            bind(path,data,[prompt(t,args.level) for t in data],
                 {**spec,'measurement_source_sha256':file_hash(__file__),'measurement_tier':args.tier},
                 'observed-task-latency-v2',budget,ctx)
            previous=load(path) if path.exists() else [];done={r['item_id'] for r in previous}
            idkey='qid' if args.level==0 else 'id'
            if len(done)!=len(previous) or done-{t[idkey] for t in data}:
                raise ValueError('Duplicate or foreign task-latency rows')
            todo=[t for t in data if t[idkey] not in done]
            if not todo:
                continue
            stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            with LocalModel(spec,ctx=ctx,log_dir=str(root/'server_logs'/stamp)) as model,path.open('a') as stream:
                model.chat(prompt(data[0],args.level),max_tokens=budget)  # unscored warm-up
                for task in todo:
                    start=time.perf_counter();built=prompt(task,args.level)
                    reply=model.chat(built,max_tokens=budget)
                    if reply.get('error'):
                        raise RuntimeError(reply['error'])
                    simulation_s=0.;errors=None
                    if args.level==0:
                        predicted=parse_l0(reply['text']);success=predicted==task['answer'];valid=predicted is not None
                    elif args.level==1:
                        predicted,_=parse_reply(reply['text']);success=predicted==task['label'];valid=predicted is not None
                    else:
                        scored={'id':task['id'],**parse_answer(reply['text'],task)};valid=scored['valid'];report=None
                        if valid:
                            t0=time.perf_counter()
                            try:
                                report=sim.run_retry({**task['env'],**scored['knobs']},use_cache=False)
                            except (RuntimeError,OSError,subprocess.TimeoutExpired) as error:
                                report={'error':str(error)}
                            simulation_s=time.perf_counter()-t0
                        score_row(scored,task,report);success=scored['success'];errors=scored.get('sim_error')
                    if errors:
                        diagnostic=root/'diagnostics';diagnostic.mkdir(exist_ok=True)
                        failure_stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
                        (diagnostic/f'{key}_{failure_stamp}.json').write_text(json.dumps(dict(
                            item_id=task[idkey],simulation_error=errors,raw=reply['text'],
                            scenario={**task['env'],**scored['knobs']}),indent=2))
                        raise RuntimeError('Task-latency simulation failed after retries; diagnostic preserved; resume required')
                    elapsed=time.perf_counter()-start
                    row=dict(item_id=task[idkey],tier=args.tier,level=args.level,task_s=elapsed,
                             inference_request_s=reply['latency_s'],simulation_s=simulation_s,valid=valid,
                             success=success,simulation_error=errors,output_tokens=reply.get('completion_tokens'),
                             raw=reply['text'],timings=reply.get('timings'),
                             semantics='Observed prompt construction, request, parsing and (L2) uncached offline simulation; excludes model load and file I/O. Not live RIC actuation latency.')
                    stream.write(json.dumps(row)+'\n');stream.flush()
                    print(key,task[idkey],round(elapsed,3),flush=True)


if __name__=='__main__':
    main()
