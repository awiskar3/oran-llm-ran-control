#!/usr/bin/env python3
"""Uniform v2 evaluator for local and vendor configurations, safe repeats."""
import argparse
import json
import sys
import datetime
import os
import subprocess
from pathlib import Path
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.llm import LocalModel,load_registry
from oranllm.providers import ProviderModel
from oranllm.provider_provenance import bind_provider
from oranllm.provenance import bind,experiment_lock,file_hash
from level0_eval import PROMPT as L0_PROMPT,format_options,parse_answer as l0_parse
from level1_eval import build_prompt as l1_prompt,parse_reply,MAX_TOKENS_DIRECT,DIRECT
from oranllm.stress import parse_multiple
from level2_eval import build_prompt as l2_prompt,parse_answer,MAX_TOKENS,simulate


def cuda_process_sample(pid):
    """Bind visible NVIDIA memory to this exact llama-server process."""
    gpu=subprocess.run(['nvidia-smi','--query-gpu=name,uuid,memory.total,driver_version',
        '--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10,check=True)
    rows=subprocess.run(['nvidia-smi','--query-compute-apps=pid,used_gpu_memory',
        '--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10,check=True)
    allocations=[]
    for line in rows.stdout.splitlines():
        fields=[v.strip() for v in line.split(',')]
        if len(fields)!=2:continue
        try:process_id,memory=int(fields[0]),float(fields[1])
        except ValueError:continue
        if process_id==pid and memory>0:allocations.append(memory)
    if not allocations:
        raise RuntimeError(f'nvidia-smi did not report positive device memory for llama-server PID {pid}')
    return dict(method='nvidia-smi-compute-pid',server_pid=pid,
        gpu_inventory=[line.strip() for line in gpu.stdout.splitlines() if line.strip()],
        process_memory_mib=max(allocations),sampled_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())

# Names disclose proxy semantics instead of claiming encoded standards compliance.
ALIASES={'SINR(dB)':'L1M.RS-SINR-proxy(dB)', 'Thp(Mbps)':'DRB.UEThpDl-proxy(Mbps)',
         'Delay(ms)':'DRB.RlcSduDelayDl-proxy(ms)'}


def prompt(item,level,variant=0):
    if level==0:
        return L0_PROMPT.format(question=item['question'],options=format_options(item['choices']))
    p=(l1_prompt if level==1 else l2_prompt)(item)
    p=p.replace('E2SM-KPM measurement report collected from a 5G NR network',
                'KPM-like static measurement snapshot from a simulated 5G NR network')
    p=p.replace('E2SM-KPM report, DL','KPM-like static measurement snapshot, DL')
    if level==1 and item.get('split')=='combined':
        p=p.replace('Which single network state best explains this report?',
                    'Which network states jointly explain this report? Select all supported causes.')
        p=p.replace(DIRECT,'Respond with only a JSON array of the exact listed state names. Use ["normal"] only for a healthy network.')
    for old,new in ALIASES.items():
        p=p.replace(old,new)
    p+='\nMeasurement names are proxies: throughput, delay, loss and jitter are end-to-end flow statistics; this is a static KPM-like snapshot.'
    if level==2:
        p+=' These are offline configuration proposals, with no live E2SM-RC control path.'
    if variant==1:
        p=p.replace('Which single network state best explains this report?',
                    'Select the one listed network state most consistent with these measurements.')
        p=p.replace('Choose new settings so that the network meets the intent.',
                    'Return allowed setting changes that satisfy the operator intent and the side constraint.')
    elif variant==2:
        p=p.replace('You are an O-RAN RAN analytics expert working as an rApp in the Non-RT RIC.',
                    'Act as an O-RAN analyst and infer the network state from the measured downlink indicators.')
        p=p.replace('You are an O-RAN RAN control expert working as an xApp in the Near-RT RIC.',
                    'Act as an O-RAN controller and use the measured downlink indicators to select configuration changes.')
    return p


def registry(provider_config=None):
    r=load_registry()
    p=Path('configs/phase1_controls.yaml')
    if p.exists():
        for key,spec in yaml.safe_load(p.read_text())['models'].items():
            r[key]={**spec,'key':key}
            if spec.get('path'):
                r[key]['path']=str(Path(spec['path']).expanduser())
    if provider_config:
        for key,spec in yaml.safe_load(Path(provider_config).read_text())['models'].items():
            if key in r:
                raise ValueError(f'Provider configuration collides with registered model: {key}')
            if spec.get('provider') not in ('openai','anthropic','google'):
                raise ValueError(f'Unsupported provider: {key}')
            if not isinstance(spec.get('model_id'),str) or not spec['model_id'].strip() or not spec.get('credential_env'):
                raise ValueError(f'Exact model ID and credential environment variable required: {key}')
            r[key]={**spec,'key':key}
    return r



def simulate_complete(path,items,workers,rounds=3):
    """Retry only unscored/error rows; never call a failed simulation a task error."""
    pending=[]
    for attempt in range(rounds):
        simulate(str(path),items,workers)
        rows=[json.loads(s) for s in Path(path).read_text().splitlines()]
        if len(rows)!=len(items) or {r['id'] for r in rows}!={t['id'] for t in items}:
            raise ValueError('Complete unique proposals required for simulation recovery')
        pending=[r['id'] for r in rows if 'success' not in r or r.get('sim_error')]
        if not pending:
            return
        print(f'Simulation recovery round {attempt+1}: {len(pending)} unfinished proposals',flush=True)
    raise RuntimeError(f'Unfinished simulations preserved for safe resume: {pending}')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--level',type=int,choices=(0,1,2),required=True)
    ap.add_argument('--data',required=True)
    ap.add_argument('--out-dir',required=True)
    ap.add_argument('--models',required=True)
    ap.add_argument('--provider-config',help='Explicit provider registry with pinned model IDs; never inferred from credentials')
    ap.add_argument('--variant',type=int,default=0,choices=(0,1,2))
    ap.add_argument('--workers',type=int,default=6)
    ap.add_argument('--simulate',action='store_true')
    args=ap.parse_args()
    items=[json.loads(s) for s in Path(args.data).read_text().splitlines()]
    idkey='qid' if args.level==0 else 'id'
    if not items or len({i[idkey] for i in items}) != len(items):
        raise ValueError('nonempty unique dataset required')
    specs=registry(args.provider_config)
    out=Path(args.out_dir); out.mkdir(parents=True,exist_ok=True)
    budget=8 if args.level==0 else MAX_TOKENS_DIRECT if args.level==1 else MAX_TOKENS
    ctx=2048 if args.level==0 else 8192
    parser='l0-v1' if args.level==0 else 2
    prompts=[prompt(t,args.level,args.variant) for t in items]
    for key in args.models.split(','):
        spec=specs[key]
        if args.level==1 and any(item.get('split')=='combined' for item in items):
            spec={**spec,'answer_protocol':dict(name='phase1-multiple-causes',
                  parser_source_sha256=file_hash('src/oranllm/stress.py'))}
        path=out/f'{key}.jsonl'
        with experiment_lock(path):
            if spec.get('provider'):
                bind_provider(path,items,prompts,spec,parser,budget)
            else:
                bind(path,items,prompts,spec,parser,budget,ctx)
            previous=[json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
            if len({r[idkey] for r in previous}) != len(previous):
                raise ValueError('duplicate answers')
            done={r[idkey] for r in previous}
            if done-set(t[idkey] for t in items):
                raise ValueError('foreign answers')
            todo=[(t,p) for t,p in zip(items,prompts) if t[idkey] not in done]
            print(f'{key}: {len(done)} complete; {len(todo)} remaining',flush=True)
            if todo:
                cls=ProviderModel if 'provider' in spec else LocalModel
                stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
                server_logs=out/'server_logs'/stamp
                with cls(spec,ctx=ctx,log_dir=str(server_logs)) as model, path.open('a') as f:
                    if isinstance(model,LocalModel) and model.proc is not None:
                        runtime=dict(model=key,command=model.proc.args,process_id=model.proc.pid,started_utc=stamp)
                        if os.environ.get('PHASE1_GPU_CAPTURE')=='1':
                            runtime['cuda_process_evidence']=cuda_process_sample(model.proc.pid)
                        (server_logs/'runtime.json').write_text(json.dumps(runtime,indent=2))
                    for n,(item,p) in enumerate(todo,1):
                        reply=model.chat(p,max_tokens=budget)
                        if reply.get('error'):
                            raise RuntimeError(f'{key}: transport/model failure: {reply["error"]}')
                        if args.level==0:
                            pred=l0_parse(reply['text'])
                            row=dict(qid=item['qid'],difficulty=item['difficulty'],answer=item['answer'],
                                     pred=pred,correct=pred==item['answer'])
                        elif args.level==1:
                            if item.get('split')=='combined':
                                pred=parse_multiple(reply['text'])
                                row=dict(id=item['id'],labels=item['labels'],pred=pred,parse='multi-cause-json-v1',
                                         correct=pred==sorted(item['labels']))
                            else:
                                pred,how=parse_reply(reply['text'])
                                row=dict(id=item['id'],label=item['label'],pred=pred,parse=how,correct=pred==item['label'])
                        else:
                            row=dict(id=item['id'],**parse_answer(reply['text'],item))
                        row.update(raw=reply.pop('text'),**reply,parser=parser,max_tokens=budget,prompt_variant=args.variant)
                        f.write(json.dumps(row)+'\n'); f.flush()
                        if n%25==0:
                            print(f'{key}: {n}/{len(todo)}',flush=True)
            if args.level==2 and args.simulate:
                simulate_complete(path,items,args.workers)



if __name__=='__main__':
    main()
