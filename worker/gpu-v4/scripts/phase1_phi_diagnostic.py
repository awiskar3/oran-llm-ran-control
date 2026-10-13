#!/usr/bin/env python3
"""Prespecified missing-LongRoPE sensitivity; never replace primary artifacts."""
import argparse
import fcntl
import json
import math
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oranllm.provenance import digest,file_hash,experiment_lock
from oranllm.gguf_longrope import repack
from oranllm.stats import wilson
from phase1_execute import environment
from phase1_postprocess import load,verify_answers,verify_result
import phase1_evaluate as evaluator

OUT=ROOT/'reports/phase1/diagnostics/phi_longrope_v1'


def prepare():
    original=evaluator.registry()['phi3.5-mini-oransight'];source=Path(original['path'])
    config_path=ROOT/'reports/phase1/external_source/phi_context_audit/domain_config_pinned.json'
    config=json.loads(config_path.read_text());rope=config['rope_scaling']
    if config['model_type']!='llama' or rope['rope_type']!='longrope':
        raise ValueError('Pinned diagnostic configuration differs from expected source')
    original_context=config['original_max_position_embeddings']
    scale=config['max_position_embeddings']/original_context
    variants={'declared-attention':rope['attention_factor'],
              'phi-formula-attention':math.sqrt(1+math.log(scale)/math.log(original_context))}
    data=ROOT/'data/phase1/l1_control60.jsonl';items=load(data);main=load(ROOT/'data/phase1/l1_v2.jsonl')
    lookup={r['id']:r for r in main}
    if len(items)!=60 or len({r['id'] for r in items})!=60 or any(digest(r)!=digest(lookup.get(r['id'])) for r in items):
        raise ValueError('Existing fixed stratified 60-item subset required')
    protocol=dict(n=60,dataset_sha256=digest(items),source_config_sha256=file_hash(config_path),
        original_artifact_sha256=file_hash(source),variants=variants,original_context=original_context,
        long_factor=rope['long_factor'],short_factor=rope['short_factor'],
        frequency_scale=1,context=8192,max_tokens=128,temperature=0,seed=1234,
        repack_source_sha256=file_hash(ROOT/'src/oranllm/gguf_longrope.py'),
        diagnostic_source_sha256=file_hash(__file__),
        note='Exploratory artifact-configuration sensitivity. Both attention settings are declared before inference: upstream explicit value and official Phi converter formula. Frequency factors already encode wavelength scaling; no extra linear frequency scaling. No learned weights changed, no primary artifact replaced, no variant chosen by accuracy. Current upstream config is not proof of the original 2024 conversion/training configuration.')
    OUT.mkdir(parents=True,exist_ok=True);protocol_path=OUT/'protocol.json'
    if protocol_path.exists() and json.loads(protocol_path.read_text())!=protocol:
        raise ValueError('Incompatible diagnostic protocol; preserve v1 and use a new version')
    protocol_path.write_text(json.dumps(protocol,indent=2)+'\n')
    specs={}
    for variant,factor in variants.items():
        key='phi-oransight-longrope-'+variant;target=ROOT/'data/phase1/models'/f'{key}.gguf'
        metadata_path=OUT/(variant+'_artifact.json')
        if metadata_path.exists():
            record=json.loads(metadata_path.read_text())
            if record['protocol_sha256']!=digest(protocol) or record['artifact_sha256']!=file_hash(target):
                raise ValueError('Diagnostic artifact identity mismatch')
        else:
            result=repack(source,target,rope['long_factor'],rope['short_factor'],original_context,factor)
            record=dict(protocol_sha256=digest(protocol),artifact_sha256=file_hash(target),path=str(target),**result)
            metadata_path.write_text(json.dumps(record,indent=2)+'\n')
        specs[key]={**original,'key':key,'path':str(target),
                    'artifact_diagnostic':dict(protocol_sha256=digest(protocol),variant=variant)}
    return specs,data,items,main


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run',action='store_true');args=parser.parse_args()
    import os
    os.chdir(ROOT);os.environ.update(environment())
    with experiment_lock(OUT/'stage'):
        specs,data,items,full=prepare()
        print('Prepared two byte-preserving diagnostic artifacts; primary artifacts unchanged',flush=True)
        if not args.run:
            return
        root=ROOT/'results/phase1/phi_longrope_v1'
        with (ROOT/'results/phase1/.local_inference.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            # The standard evaluator retains all task/prompt/parser/decoding rules.
            # Registry extension is confined to this isolated diagnostic process.
            evaluator.registry=lambda provider_config=None:specs
            sys.argv=['phase1_evaluate.py','--level','1','--data',str(data),'--out-dir',str(root),
                      '--models',','.join(specs)]
            evaluator.main()
        original_path=ROOT/'results/phase1/l1_v2/phi3.5-mini-oransight.jsonl'
        verify_result(original_path,full,1);verify_answers(original_path,full,1)
        baseline={r['id']:r for r in load(original_path)};selected_ids={r['id'] for r in items}
        baseline={key:value for key,value in baseline.items() if key in selected_ids}
        rows=[]
        for key in specs:
            path=root/(key+'.jsonl');verify_result(path,items,1);verify_answers(path,items,1)
            answers=load(path);n=len(answers)
            flips=sum(r['pred']!=baseline[r['id']]['pred'] for r in answers)
            rows.append(dict(model=key,n=n,invalid=sum(r['pred'] is None for r in answers),
                correct=sum(r['correct'] for r in answers),parsed_flips=flips,
                flip_wilson95=wilson(flips,n),accuracy=sum(r['correct'] for r in answers)/n,
                baseline_accuracy=sum(r['correct'] for r in baseline.values())/n,
                baseline_invalid=sum(r['pred'] is None for r in baseline.values()),
                result_sha256=file_hash(path)))
        (OUT/'results.json').write_text(json.dumps(dict(models=rows,primary_replacement=False,
            baseline_result_sha256=file_hash(original_path),protocol_sha256=digest(json.loads((OUT/'protocol.json').read_text())),
            interpretation='Configuration sensitivity on a fixed existing 60-item subset; not a confirmatory seventh domain comparison, causal explanation, or validated reconstruction. Preserve both variants and original scores regardless of outcome.'),indent=2)+'\n')
        print('Completed isolated artifact diagnostic',flush=True)


if __name__=='__main__':
    main()
