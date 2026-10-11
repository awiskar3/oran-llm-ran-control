#!/usr/bin/env python3
"""Reproducible authorized Phase 1 stages; no remote writes or branch changes."""
import argparse
import datetime
import json
import os
import subprocess
import sys
import time
import fcntl
import yaml
from contextlib import nullcontext
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oranllm.llm import load_registry
from oranllm.provenance import experiment_lock,digest
from phase1_evaluate import registry
from phase1_controls import subset,flips,load

CORE=','.join(load_registry())
CONTROL='llama3.2-1b,qwen2.5-7b,qwen2.5-7b-oransight'
PY=str(ROOT/'.venv/bin/python')
DRIVER_HASH=digest(Path(__file__).read_text())


def environment(ngl=99):
    return {**os.environ,'LLM_NGL':str(ngl),'LLM_THREADS':'6','PHASE1_SIM':'1',
            'NS3_DIR':str(ROOT/'.phase1_runtime/ns-3-dev'),
            'SIM_SOURCE':str(ROOT/'sim/oran-kpm-scenario-v2.cc'),
            'SIM_CACHE_DIR':str(ROOT/'data/phase1/sim_cache_corrected')}


def run(script,*arguments,ngl=99):
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    path=ROOT/'reports/phase1/runtime'/f'{stamp}_{Path(script).stem}.log'
    path.parent.mkdir(parents=True,exist_ok=True)
    command=[PY,str(ROOT/script),*map(str,arguments)]
    env=environment(ngl)
    strings=list(map(str,arguments))
    if '--level' in strings and strings[strings.index('--level')+1]=='0':
        env.pop('PHASE1_SIM',None)
    print('RUN',command,'LOG',path,flush=True)
    inference=Path(script).name in ('phase1_evaluate.py','phase1_efficiency.py','phase1_task_latency.py','phase1_template_probe.py')
    lock_path=ROOT/'results/phase1/.local_inference.lock';lock_path.parent.mkdir(parents=True,exist_ok=True)
    with (lock_path.open('a') if inference else nullcontext()) as lock,path.open('w') as log:
        if inference:
            fcntl.flock(lock,fcntl.LOCK_EX)
        result=subprocess.run(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'Phase 1 command failed ({result.returncode}); preserved log: {path}')


def wait_dataset(level,wait):
    path=ROOT/f'data/phase1/l{level}_v2.jsonl'
    while True:
        if path.exists():
            rows=load(path)
            if len(rows)==(600 if level==1 else 240):
                run('scripts/phase1_validate.py','--level',level,'--data',path)
                return path
        if not wait:
            raise RuntimeError(f'Full validated L{level} dataset is not yet available')
        print(f'WAIT full L{level} dataset; current n={len(rows) if path.exists() else 0}',flush=True)
        time.sleep(30)


def evaluate(level,wait):
    data=ROOT/'data/phase1/l0_subset.jsonl' if level==0 else wait_dataset(level,wait)
    target='results/phase1/l0_v4' if level==0 else f'results/phase1/l{level}_v2'
    keys=CORE.split(',');delegated=delegated_models(level)
    local=[key for key in keys if key not in delegated]
    if local:
        run('scripts/phase1_evaluate.py','--level',level,'--data',data,'--out-dir',target,
            '--models',','.join(local),*(['--simulate','--workers','4'] if level==2 else []))
    wait_delegated(level,[key for key in keys if key in delegated],data,wait)
    run('scripts/phase1_analyze.py','--level',level,'--data',data,'--results',target,
        *(['--additional-results','results/phase1/l0_controls_v4'] if level==0 else []))
    run('scripts/phase1_figures.py')


def control_reference(level):
    # Primary CUDA inference is not a same-host Metal baseline.
    separate = level == 2 and bool(set(CONTROL.split(',')) & delegated_models(level))
    return f'results/phase1/l{level}_metal_reference' if separate else f'results/phase1/l{level}_v2'


def controls(level,wait):
    data=wait_dataset(level,wait);subset(level,data)
    required=len(load(data))
    while True:
        ready=True
        for model in CONTROL.split(','):
            path=ROOT/f'results/phase1/l{level}_v2/{model}.jsonl'
            records=load(path) if path.exists() else []
            if len(records)!=required or (level==2 and any('success' not in r or r.get('sim_error') for r in records)):
                ready=False
        if ready:
            break
        if not wait:
            raise RuntimeError('Primary comparison models must finish before robustness controls')
        print('WAIT primary comparison results',flush=True);time.sleep(30)
    small=ROOT/f'data/phase1/l{level}_control60.jsonl'
    reference_dir=control_reference(level)
    if reference_dir != f'results/phase1/l{level}_v2':
        run('scripts/phase1_evaluate.py','--level',level,'--data',small,
            '--out-dir',reference_dir,'--models',CONTROL)
    comparisons=[]
    for repeat in (1,2):
        target=f'results/phase1/l{level}_repeat{repeat}'
        run('scripts/phase1_evaluate.py','--level',level,'--data',data if level==1 else small,
            '--out-dir',target,'--models',CONTROL)
        comparisons.append((f'same-host-repeat{repeat}',target,data if level==1 else small))
    target=f'results/phase1/l{level}_cpu'
    run('scripts/phase1_evaluate.py','--level',level,'--data',data if level==1 else small,
        '--out-dir',target,'--models',CONTROL,ngl=0)
    comparisons.append(('CPU-vs-Metal',target,data if level==1 else small))
    for variant in (1,2):
        target=f'results/phase1/l{level}_paraphrase{variant}'
        run('scripts/phase1_evaluate.py','--level',level,'--data',small,
            '--out-dir',target,'--models',CONTROL,'--variant',variant)
        comparisons.append((f'paraphrase{variant}',target,small))
    rows=[]
    for name,directory,subset_path in comparisons:
        for model in CONTROL.split(','):
            reference=ROOT/reference_dir/f'{model}.jsonl'
            alternative=ROOT/directory/f'{model}.jsonl'
            rows.append(dict(condition=name,model=model,**flips(level,reference,alternative,subset_path)))
    for model in CONTROL.split(','):
        rows.append(dict(condition='repeat1-vs-repeat2',model=model,**flips(level,
            ROOT/f'results/phase1/l{level}_repeat1/{model}.jsonl',
            ROOT/f'results/phase1/l{level}_repeat2/{model}.jsonl',data if level==1 else small)))
    (ROOT/f'reports/phase1/l{level}_flip_rates.json').write_text(json.dumps(rows,indent=2))


def delegated_models(level):
    config=ROOT/'configs/phase1_gpu_ownership.yaml'
    if not config.exists():
        return set()
    spec=yaml.safe_load(config.read_text())
    return set(spec['models'].get(level,[])) if spec.get('active') else set()


def wait_delegated(level,models,data,wait):
    from phase1_postprocess import verify_result,verify_answers,verify_task_protocol
    items=load(data)
    while models:
        missing=[]
        for model in models:
            path=ROOT/f'results/phase1/l{level}_v2/{model}.jsonl'
            if not path.exists() or not Path(str(path)+'.gpu.json').exists():
                missing.append(model)
                continue
            try:
                # The importer holds this lock through simulator scoring. A visible
                # sidecar alone does not mean the result is ready for validation.
                with experiment_lock(path):
                    verify_result(path,items,level)
                    verify_answers(path,items,level)
                    verify_task_protocol(path,items,level)
            except RuntimeError as error:
                if not isinstance(error.__cause__, BlockingIOError):
                    raise
                missing.append(model)
        if not missing:
            return
        if not wait:
            raise RuntimeError(f'Waiting for validated delegated GPU results: {missing}')
        print('WAIT imported GPU results',level,missing,flush=True)
        time.sleep(30)


def public_controls(level,wait):
    data=ROOT/'data/phase1/l0_subset.jsonl' if level==0 else wait_dataset(level,wait)
    specs=registry()
    added=[k for k in specs if k not in load_registry()]
    delegated=delegated_models(level)
    for model in added:
        if model in delegated:
            continue
        while not Path(specs[model]['path']).exists():
            if not wait:
                raise RuntimeError(f'Model artifact not yet available: {model}')
            print('WAIT model',model,flush=True);time.sleep(30)
        # L0 default primary files were created by the original client; keep them
        # frozen and write all added configurations into their own directory.
        target='results/phase1/l0_controls_v4' if level==0 else f'results/phase1/l{level}_v2'
        run('scripts/phase1_evaluate.py','--level',level,'--data',data,'--out-dir',target,'--models',model,
            *(['--simulate','--workers','4'] if level==2 else []))
    wait_delegated(level,[key for key in added if key in delegated],data,wait)
    run('scripts/phase1_analyze.py','--level',level,'--data',data,'--results',
        'results/phase1/l0_v4' if level==0 else f'results/phase1/l{level}_v2',
        *(['--additional-results','results/phase1/l0_controls_v4'] if level==0 else []))
    run('scripts/phase1_figures.py')


def stress(wait):
    wait_dataset(1,wait)
    available=','.join(k for k,s in registry().items() if Path(s.get('path','missing')).is_file())
    for split in ('prevalence','borderline','combined'):
        run('scripts/phase1_stress.py','--split',split,'--workers','4')
        run('scripts/phase1_validate_stress.py','--split',split)
    # Prepare independent datasets while the GPU is busy with primary inference.
    # Inference remains serialized and efficiency waits for all generators.
    for split in ('prevalence','borderline','combined'):
        run('scripts/phase1_evaluate.py','--level','1','--data',f'data/phase1/l1_stress_{split}.jsonl',
            '--out-dir',f'results/phase1/stress_{split}','--models',available)
        run('scripts/phase1_analyze_stress.py','--split',split)



def active_experiment_workers():
    import psutil
    names=('phase1_generate_l1.py','level2_generate.py','phase1_stress.py',
           'phase1_evaluate.py','phase1_task_latency.py','phase1_efficiency.py',
           'llama-server','ns3.48-oran-kpm')
    workers=[]
    for process in psutil.process_iter(['pid','cmdline']):
        if process.pid==os.getpid():
            continue
        command=' '.join(process.info['cmdline'] or [])
        if not any(name in command for name in names):
            continue
        try:
            if Path(process.cwd()).resolve()==ROOT:
                workers.append(process.pid)
        except (psutil.NoSuchProcess,psutil.AccessDenied):
            continue
    return workers


def wait_for_isolation(wait):
    prerequisites=('generate-l1','evaluate-l0','public-l0','evaluate-l1','public-l1',
                   'controls-l1','evaluate-l2','public-l2','controls-l2','stress')
    while True:
        missing=[stage for stage in prerequisites if not
                 (ROOT/'reports/phase1/runtime'/f'{stage}.complete.json').is_file()]
        workers=active_experiment_workers()
        if not missing and not workers:
            return
        if not wait:
            raise RuntimeError(f'Isolated efficiency prerequisites incomplete: {missing}; active workers {workers}')
        print(f'WAIT isolated efficiency; unfinished stages={missing}; worker PIDs={workers}',flush=True)
        time.sleep(30)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',required=True,choices=(
        'generate-l1','evaluate-l0','evaluate-l1','evaluate-l2','controls-l1','controls-l2','public-l0','public-l1','public-l2','stress','efficiency','manifest','template-probe','host-health','awake-guard'))
    ap.add_argument('--wait',action='store_true');args=ap.parse_args()
    os.chdir(ROOT)
    branch=subprocess.check_output(['git','branch','--show-current'],text=True).strip()
    if branch!='phase1-benchmark':
        raise RuntimeError('Only phase1-benchmark is authorized')
    with experiment_lock(ROOT/'reports/phase1/runtime'/args.stage):
        if args.stage=='generate-l1':
            run('scripts/phase1_generate_l1.py','--workers','4')
            wait_dataset(1,False)
        elif args.stage.startswith('evaluate-'):
            evaluate(int(args.stage[-1]),args.wait)
        elif args.stage.startswith('controls-'):
            controls(int(args.stage[-1]),args.wait)
        elif args.stage.startswith('public-'):
            public_controls(int(args.stage[-1]),args.wait)
        elif args.stage=='stress':
            stress(args.wait)
        elif args.stage=='manifest':
            for kind in ('l0','simulator'):
                run('scripts/phase1_manifest.py','--kind',kind)
            run('scripts/phase1_model_manifest.py')
        elif args.stage=='template-probe':
            run('scripts/phase1_template_probe.py')
        elif args.stage=='host-health':
            run('scripts/phase1_host_health.py')
        elif args.stage=='awake-guard':
            run('scripts/phase1_awake_guard.py')
        else:
            # Fail safely or wait: competing simulations invalidate this tier.
            wait_for_isolation(args.wait)
            available=','.join(k for k,s in registry().items() if Path(s.get('path','missing')).is_file())
            for tier,ngl in [('Apple-Metal-single-stream',99),('Apple-CPU-single-stream',0)]:
                run('scripts/phase1_efficiency.py','--models',available,'--tier',tier,ngl=ngl)
                for level in (0,1,2):
                    if level:
                        wait_dataset(level,args.wait)
                    run('scripts/phase1_task_latency.py','--level',level,'--models',available,'--tier',tier,ngl=ngl)
        if args.stage=='efficiency':
            run('scripts/phase1_analyze_efficiency.py')
            run('scripts/phase1_figures.py')
        manifest=ROOT/'reports/phase1/runtime'/f'{args.stage}.complete.json'
        manifest.write_text(json.dumps(dict(stage=args.stage,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                          driver_sha256=DRIVER_HASH),indent=2))
        print('COMPLETE',args.stage,flush=True)


if __name__=='__main__':
    main()
