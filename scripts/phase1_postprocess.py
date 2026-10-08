#!/usr/bin/env python3
"""Wait for available experiments, then regenerate review artifacts fail-safely.

This prepares validation material; it does not declare the research complete,
push, commit, or substitute for the agent/researcher's final repository review.
"""
import argparse
import datetime
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oranllm.provenance import digest,file_hash,experiment_lock
from phase1_evaluate import registry,prompt
from oranllm.llm import load_registry
from phase1_efficiency import validate_repeats,RAW_PROMPT
from level0_eval import parse_answer as parse_l0
from level1_eval import parse_reply
from level2_eval import parse_answer as parse_l2
from oranllm.stress import parse_multiple


def load(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]


def verify_identity(path,items):
    meta=json.loads(Path(str(path)+'.meta.json').read_text());identity=meta['identity']
    if digest(identity)!=meta['identity_sha256'] or identity['dataset_sha256']!=digest(items):
        raise ValueError('Invalid final result identity: '+str(path))
    return identity


def verify_model_identity(path,manifest):
    meta=json.loads(Path(str(path)+'.meta.json').read_text());identity=meta['identity']
    expected={k:v for k,v in manifest['configuration'].items() if k!='path'}
    if (digest(identity)!=meta['identity_sha256'] or path.stem!=manifest['model'] or
        identity.get('artifact_sha256')!=manifest['artifact_sha256'] or
        any(identity.get('model',{}).get(k)!=v for k,v in expected.items())):
        raise ValueError('Result model/artifact disagrees with final manifest: '+str(path))
    template=manifest.get('effective_template_override')
    if identity.get('serving',{}).get('chat_template_file_sha256')!=(template['sha256'] if template else None):
        raise ValueError('Result native template disagrees with final manifest: '+str(path))


def verify_task_protocol(path,items,level):
    identity=verify_identity(path,items)
    expected=dict(prompt_sha256=digest([prompt(t,level) for t in items]),
        parser='l0-v1' if level==0 else 2,max_tokens=(8,128,1024)[level],
        context=2048 if level==0 else 8192,temperature=0,seed=1234)
    if any(identity.get(k)!=v for k,v in expected.items()):
        raise ValueError('Nonuniform primary/stress task protocol: '+str(path))
    required_sources={'src/oranllm/llm.py','src/oranllm/kpm.py','sim/oran-kpm-scenario.cc',
                      'src/level0_eval.py','src/level1_eval.py','src/level2_eval.py'}
    if set(identity.get('sources',{}))!=required_sources or any(
            file_hash(ROOT/source)!=sha for source,sha in identity.get('sources',{}).items()):
        raise ValueError('Primary/stress local source identity mismatch: '+str(path))
    if level==1 and any(t.get('split')=='combined' for t in items):
        expected_multiple=dict(name='phase1-multiple-causes',parser_source_sha256=file_hash(ROOT/'src/oranllm/stress.py'))
        if identity.get('model',{}).get('answer_protocol')!=expected_multiple:
            raise ValueError('Combined-cause parser identity mismatch: '+str(path))


def verify_result(path,items,level,require_scoring=True):
    verify_identity(path,items)
    rows=load(path);idkey='qid' if level==0 else 'id'
    if len(rows)!=len(items) or {r[idkey] for r in rows}!={r[idkey] for r in items}:
        raise ValueError('Incomplete/duplicate final result: '+str(path))
    if any(r.get('error') or (level==2 and ((require_scoring and 'success' not in r) or r.get('sim_error'))) for r in rows):
        raise ValueError('Unresolved execution error: '+str(path))
    if Path(str(path)+'.gpu.json').exists():
        verify_gpu_import(path,items,level)


def verify_gpu_import(path,items,level):
    from phase1_gpu_worker import verify
    from phase1_gpu_import import receipt_evidence,verify_hardware_profile
    record=json.loads(Path(str(path)+'.gpu.json').read_text())
    envelope=json.loads((ROOT/'handoff'/record['handoff_version']/'manifest.json').read_text())
    spec=envelope['manifest']
    if digest(spec)!=envelope['sha256']:
        raise ValueError('GPU handoff manifest was changed')
    archive=(ROOT/record['raw_archive']).resolve()
    if not archive.is_relative_to(ROOT/'results/phase1/gpu_imports'):
        raise ValueError('GPU raw archive path is outside its versioned directory')
    raw=archive/path.name
    receipt=record['worker_receipt']
    verify(raw,items,level,path.stem,spec,receipt=receipt)
    verify_hardware_profile(raw,receipt,spec)
    identity=verify_identity(path,items)
    if identity!=verify_identity(raw,items):
        raise ValueError('Imported inference identity changed during scoring')
    receipt_evidence(receipt,spec,identity,archive)
    verify_preserved_inference(load(raw),load(path))
    if level==1 and file_hash(path)!=receipt['result_sha256']:
        raise ValueError('Imported L1 raw file changed')
    if level==2:
        from oranllm import sim
        scoring=dict(binary_sha256=file_hash(sim.binary()),source_sha256=file_hash(os.environ['SIM_SOURCE']),
                     cache_namespace=os.environ['SIM_CACHE_DIR'])
        if record['simulation']!=scoring:
            raise ValueError('GPU proposal scoring simulator identity changed')


def verify_preserved_inference(original,scored):
    lookup={row['id']:row for row in original}
    if len(lookup)!=len(original) or len({row['id'] for row in scored})!=len(scored) or set(lookup)!={row['id'] for row in scored}:
        raise ValueError('Imported inference membership changed')
    for row in scored:
        if any(key not in row or row[key]!=value for key,value in lookup[row['id']].items()):
            raise ValueError('Imported inference fields changed during simulation scoring')


def verify_answers(path,items,level):
    """Check saved extraction/correctness against raw replies and frozen gold."""
    idkey='qid' if level==0 else 'id';lookup={t[idkey]:t for t in items}
    for row in load(path):
        item=lookup[row[idkey]]
        if level==0:
            pred=parse_l0(row['raw']);expected=dict(pred=pred,answer=item['answer'],correct=pred==item['answer'])
        elif level==1:
            if item.get('split')=='combined':
                pred=parse_multiple(row['raw']);expected=dict(pred=pred,labels=item['labels'],correct=pred==sorted(item['labels']))
            else:
                pred,_=parse_reply(row['raw']);expected=dict(pred=pred,label=item['label'],correct=pred==item['label'])
        else:
            parsed=parse_l2(row['raw'],item)
            expected={k:parsed[k] for k in ('valid','knobs','copies_example') if k in parsed}
        if any(row.get(k)!=v for k,v in expected.items()):
            raise ValueError('Saved extraction/score disagrees with raw reply or frozen gold: '+str(path))


def verify_measurement(path,items,tier,level=None):
    identity=verify_identity(path,items)
    micro=level is None
    expected_parser='efficiency-v2' if micro else 'observed-task-latency-v2'
    expected_source='scripts/phase1_efficiency.py' if micro else 'scripts/phase1_task_latency.py'
    if (identity.get('parser')!=expected_parser or identity.get('temperature')!=0 or
        identity.get('seed')!=1234 or identity.get('max_tokens')!=(64 if micro else (8,128,1024)[level]) or
        identity.get('context')!=(8192 if micro or level else 2048) or
        identity.get('model',{}).get('measurement_source_sha256')!=file_hash(ROOT/expected_source)):
        raise ValueError('Incompatible measurement protocol: '+str(path))
    if (int(identity['serving']['ngl'])>0)!=(tier=='Apple-Metal-single-stream'):
        raise ValueError('Measurement tier conflicts with provenance: '+str(path))
    if not micro and level==2:
        expected_cache=str(ROOT/'data/phase1/sim_cache_task_latency'/tier/path.stem)
        if identity.get('simulation',{}).get('cache_namespace')!=expected_cache:
            raise ValueError('L2 measurement must preserve benchmark cache evidence: '+str(path))
    rows=load(path)
    if micro:
        validate_repeats(rows,10,tier)
        if len(rows)!=10 or identity.get('prompt_sha256')!=digest([
            RAW_PROMPT,'First 256 tokenizer IDs; raw completion; 64 output cap; one warmup']):
            raise ValueError('Incomplete or incompatible efficiency repetitions: '+str(path))
    else:
        idkey='qid' if level==0 else 'id'
        if (len(rows)!=len(items) or len({r['item_id'] for r in rows})!=len(rows) or
            {r['item_id'] for r in rows}!={r[idkey] for r in items}):
            raise ValueError('Incomplete/foreign task latency: '+str(path))
        if any(r.get('tier')!=tier or r.get('level')!=level or r.get('simulation_error') for r in rows):
            raise ValueError('Incompatible or failed task latency: '+str(path))
    fields=('request_s',) if micro else ('task_s','inference_request_s','simulation_s')
    if any(not isinstance(r.get(k),(int,float)) or not math.isfinite(r[k]) or r[k]<0
           for r in rows for k in fields):
        raise ValueError('Invalid measurement duration: '+str(path))
    if not micro and any(r['task_s']+1e-6<r['inference_request_s']+r['simulation_s'] for r in rows):
        raise ValueError('Inconsistent task versus component duration: '+str(path))
    if micro and any(not isinstance(r.get('output_tokens'),int) or not 0<=r['output_tokens']<=64 or
                     r.get('actual_prompt_tokens') not in (None,256) for r in rows):
        raise ValueError('Invalid fixed-token measurement counts: '+str(path))


def verify_control_subset(level,main_items):
    path=ROOT/f'data/phase1/l{level}_control60.jsonl'
    items=load(path);manifest=json.loads(Path(str(path)+'.manifest.json').read_text())
    source=ROOT/f'data/phase1/l{level}_v2.jsonl'
    original={r['id']:r for r in main_items}
    if (len(items)!=60 or len({r['id'] for r in items})!=60 or
        manifest['dataset_sha256']!=digest(items) or manifest['source_sha256']!=file_hash(source) or
        any(r!=original.get(r['id']) for r in items)):
        raise ValueError('Invalid control subset or provenance: '+str(path))
    return items


def run(script,*args):
    command=[str(ROOT/'.venv/bin/python'),str(ROOT/script),*map(str,args)]
    print('RUN',command,flush=True)
    result=subprocess.run(command,cwd=ROOT,env={**os.environ,'PHASE1_SIM':'1',
        'NS3_DIR':str(ROOT/'.phase1_runtime/ns-3-dev'),'SIM_SOURCE':str(ROOT/'sim/oran-kpm-scenario-v2.cc'),
        'SIM_CACHE_DIR':str(ROOT/'data/phase1/sim_cache_corrected')},capture_output=True,text=True)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    log=ROOT/'reports/phase1/runtime'/f'{stamp}_{Path(script).stem}_postprocess.log'
    log.write_text(result.stdout+result.stderr)
    if result.returncode:
        raise RuntimeError(f'Postprocessing failed: {command}; preserved log {log}')
    return dict(command=command,exit_code=result.returncode,log=str(log.relative_to(ROOT)))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--wait',action='store_true');args=ap.parse_args();os.chdir(ROOT)
    if subprocess.check_output(['git','branch','--show-current'],text=True).strip()!='phase1-benchmark':
        raise RuntimeError('Only phase1-benchmark is authorized')
    with experiment_lock(ROOT/'reports/phase1/runtime/postprocess'):
        required=('evaluate-l0','public-l0','generate-l1','evaluate-l1','public-l1','controls-l1',
                  'evaluate-l2','public-l2','controls-l2','stress','efficiency')
        while True:
            missing=[s for s in required if not (ROOT/'reports/phase1/runtime'/f'{s}.complete.json').is_file()]
            if not missing:
                break
            if not args.wait:
                raise RuntimeError('Unfinished prerequisite stages: '+str(missing))
            print('WAIT final available-experiment postprocessing:',missing,flush=True);time.sleep(30)
        specs=registry();keys=list(specs)
        if len(keys)!=19:
            raise ValueError('Frozen available roster changed; review protocol before finalization')
        checks=[];datasets={};core_keys=set(load_registry());verified_paths={}
        checks.append(run('scripts/phase1_audit.py','--validate-materials'))
        for level in (0,1,2):
            data=ROOT/('data/phase1/l0_subset.jsonl' if level==0 else f'data/phase1/l{level}_v2.jsonl')
            items=load(data)
            datasets[level]=items
            if len(items)!=(450,600,240)[level]:
                raise ValueError('Final dataset size mismatch')
            if level:
                checks.append(run('scripts/phase1_validate.py','--level',level,'--data',data))
            for key in keys:
                directory=('l0_v4' if key in core_keys else 'l0_controls_v4') if level==0 else f'l{level}_v2'
                path=ROOT/f'results/phase1/{directory}/{key}.jsonl'
                verify_result(path,items,level);verify_answers(path,items,level)
                verify_task_protocol(path,items,level);verified_paths[path]=key
            directories=['results/phase1/l0_v4','results/phase1/l0_controls_v4'] if level==0 else [f'results/phase1/l{level}_v2']
            checks.append(run('scripts/phase1_analyze.py','--level',level,'--data',data,'--results',directories[0],
                *(['--additional-results',directories[1]] if level==0 else [])))
            checks.append(run('scripts/phase1_failure_examples.py','--level',level,'--data',data,
                '--results',*directories,'--out',f'reports/phase1/l{level}_failure_examples.json'))
        for split,n in [('prevalence',300),('borderline',96),('combined',60)]:
            items=load(f'data/phase1/l1_stress_{split}.jsonl')
            if len(items)!=n or len({r['id'] for r in items})!=n:
                raise ValueError('Incomplete stress data: '+split)
            checks.append(run('scripts/phase1_validate_stress.py','--split',split))
            for key in keys:
                path=ROOT/f'results/phase1/stress_{split}/{key}.jsonl'
                verify_result(path,items,1);verify_answers(path,items,1)
                verify_task_protocol(path,items,1);verified_paths[path]=key
            checks.append(run('scripts/phase1_analyze_stress.py','--split',split))
        controls={level:verify_control_subset(level,datasets[level]) for level in (1,2)}
        from phase1_execute import CONTROL,control_reference
        for level in (1,2):
            reference_dir=control_reference(level)
            if reference_dir != f'results/phase1/l{level}_v2':
                for key in CONTROL.split(','):
                    path=ROOT/reference_dir/f'{key}.jsonl'
                    verify_result(path,controls[level],level,require_scoring=False)
                    verify_answers(path,controls[level],level)
                    verify_task_protocol(path,controls[level],level)
                    verified_paths[path]=key
            for condition in ('repeat1','repeat2','cpu','paraphrase1','paraphrase2'):
                items=datasets[level] if level==1 and condition in ('repeat1','repeat2','cpu') else controls[level]
                for key in CONTROL.split(','):
                    path=ROOT/f'results/phase1/l{level}_{condition}/{key}.jsonl'
                    verify_result(path,items,level,require_scoring=False);verify_answers(path,items,level)
                    verified_paths[path]=key
            checks.append(run('scripts/phase1_analyze_controls.py','--level',level))
        for tier in ('Apple-Metal-single-stream','Apple-CPU-single-stream'):
            for key in keys:
                path=ROOT/f'results/phase1/efficiency/{tier}/{key}.jsonl'
                verify_measurement(path,[dict(prompt_tokens=256,repeats=10,tier=tier)],tier);verified_paths[path]=key
                for level in (0,1,2):
                    items=datasets[0][::max(1,len(datasets[0])//20)][:20] if level==0 else controls[level][::3][:20]
                    path=ROOT/f'results/phase1/task_latency/{tier}/l{level}/{key}.jsonl'
                    verify_measurement(path,items,tier,level);verified_paths[path]=key
        for script in ('scripts/phase1_rendered_precision.py','scripts/phase1_analyze_efficiency.py','scripts/phase1_template_effect.py',
                       'scripts/phase1_parser_sensitivity.py','scripts/phase1_cache_manifest.py',
                       'scripts/phase1_model_manifest.py','scripts/phase1_figures.py'):
            checks.append(run(script))
        manifests=json.loads((ROOT/'reports/phase1/model_manifest.json').read_text())
        manifest_by_key={r['model']:r for r in manifests}
        if len(manifests)!=19 or set(manifest_by_key)!=set(keys) or any(r['status']!='available' for r in manifests):
            raise ValueError('Final available model manifest is incomplete or duplicated')
        for path,key in verified_paths.items():
            verify_model_identity(path,manifest_by_key[key])
        for command in ([str(ROOT/'.venv/bin/python'),'-m','pyflakes','src/','tests/','scripts/'],
                        [str(ROOT/'.venv/bin/python'),'-m','unittest','discover','tests']):
            result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
            checks.append(dict(command=command,exit_code=result.returncode,stdout=result.stdout,stderr=result.stderr))
            if result.returncode:
                raise RuntimeError('Final implementation checks failed')
        # Check every pre-existing artifact, including early scenario directories
        # and historical reports, rather than only the familiar L1/L2 paths.
        frozen=subprocess.check_output(['git','diff','--name-only','--diff-filter=MDRT','2001bcb',
                                       '--','data','results','reports'],text=True)
        if frozen.strip():
            raise RuntimeError('Historical tracked artifacts changed')
        report=dict(checked_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),checks=checks,
            historical_tracked_changes=[],available_experiment_checks_passed=True,
            verified_result_files=len(verified_paths),model_manifest_sha256=file_hash(ROOT/'reports/phase1/model_manifest.json'),
            remaining='Agent must review final evidence/figures, update paper and every requirement status, organize local result commits and produce handoff. External/human dependencies remain explicit. No remote writes performed.')
        (ROOT/'reports/phase1/postprocess_validation.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Available experiments validated; final agent/researcher review still required',flush=True)


if __name__=='__main__':
    main()
