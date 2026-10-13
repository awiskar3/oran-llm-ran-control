#!/usr/bin/env python3
"""Isolated fixed-256-token streaming microbenchmark. No invented power metrics."""
import argparse
import json
import sys
import time
import threading
import os
import datetime
from pathlib import Path
import psutil
import requests
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.llm import LocalModel
from oranllm.provenance import bind,experiment_lock,file_hash
from phase1_evaluate import registry

RAW_PROMPT='Explain radio resource management. '+(' network'*400)


def validate_repeats(rows,repeats,tier):
    indices=[r['repeat'] for r in rows]
    if len(set(indices))!=len(indices) or set(indices)!=set(range(len(rows))) or len(rows)>repeats:
        raise ValueError('Duplicate, foreign or noncontiguous efficiency repetitions')
    if any(r.get('tier')!=tier or r.get('prompt_tokens')!=256 for r in rows):
        raise ValueError('Efficiency rows have incompatible tier or token length')


def request(model,tokens):
    samples=[]
    done=threading.Event()
    process=psutil.Process(model.proc.pid)
    def sample():
        while not done.is_set():
            try:
                samples.append((time.perf_counter(),process.memory_info().rss))
            except psutil.Error:
                break
            done.wait(.05)
    monitor=threading.Thread(target=sample); monitor.start()
    first=None;first_text=None;first_token_payload_terminal=None; final={}; text=''
    t0=time.perf_counter()
    try:
        r=requests.post(model.url+'/completion',json=dict(prompt=tokens,n_predict=64,temperature=0,
                        seed=1234,cache_prompt=False,stream=True,return_tokens=True),stream=True,timeout=1800)
        r.raise_for_status()
        for line in r.iter_lines(chunk_size=1):
            if not line.startswith(b'data: '):
                continue
            data=line[6:]
            if data==b'[DONE]':
                break
            chunk=json.loads(data)
            if chunk.get('tokens') and first is None:
                first=time.perf_counter()
                first_token_payload_terminal=bool(chunk.get('stop'))
            if chunk.get('content'):
                first_text=first_text or time.perf_counter()
                text+=chunk['content']
            if chunk.get('stop'):
                final=chunk
        if not final:
            raise RuntimeError('Incomplete streamed completion; no terminal payload, repetition not recorded')
        elapsed=time.perf_counter()-t0
    finally:
        done.set(); monitor.join()
    return dict(ttft_s=first-t0 if first else None,request_s=elapsed,
                first_text_s=first_text-t0 if first_text else None,
                first_token_payload_terminal=first_token_payload_terminal,
                output_tokens=final.get('tokens_predicted'),timings=final.get('timings'),
                actual_prompt_tokens=final.get('tokens_evaluated'),
                peak_server_rss_bytes=max((m for _,m in samples),default=None),
                raw=text,ram_samples=samples,energy_j=None,peak_vram_bytes=None,
                limitation='RSS excludes some Metal allocations; no reliable calibrated power sensor')


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--models',required=True); ap.add_argument('--repeats',type=int,default=10)
    ap.add_argument('--tier',choices=('Apple-Metal-single-stream','Apple-CPU-single-stream'),required=True)
    args=ap.parse_args()
    if (int(os.environ.get('LLM_NGL','0'))>0)!=(args.tier=='Apple-Metal-single-stream'):
        raise ValueError('Tier label conflicts with configured GPU offload')
    out=Path('results/phase1/efficiency')/args.tier; out.mkdir(parents=True,exist_ok=True)
    specs=registry()
    for key in args.models.split(','):
        spec=specs[key]; path=out/f'{key}.jsonl'
        identity_spec={**spec,'measurement_source_sha256':file_hash(__file__)}
        with experiment_lock(path):
            bind(path,[dict(prompt_tokens=256,repeats=args.repeats,tier=args.tier)],
                 [RAW_PROMPT,'First 256 tokenizer IDs; raw completion; 64 output cap; one warmup'],identity_spec,
                 'efficiency-v2',64,8192)
            rows=[json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
            validate_repeats(rows,args.repeats,args.tier)
            if len(rows)==args.repeats:
                continue
            stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            with LocalModel(spec,ctx=8192,log_dir=str(out/'server_logs'/stamp)) as model:
                r=requests.post(model.url+'/tokenize',json=dict(content=RAW_PROMPT,add_special=True),timeout=30)
                r.raise_for_status(); tokens=r.json()['tokens'][:256]
                if len(tokens)!=256:
                    raise ValueError('fixed token length unavailable')
                request(model,tokens) # unscored warmup
                with path.open('a') as f:
                    for i in range(len(rows),args.repeats):
                        result=request(model,tokens)
                        if result['actual_prompt_tokens'] not in (None,256):
                            raise ValueError('Server evaluated a different prompt length from the fixed 256-token input')
                        result.update(repeat=i,tier=args.tier,prompt_tokens=256,
                                      ttft_semantics='Time to first streamed generated token-ID payload, including empty-text/special-token output; terminal-only payloads flagged',
                                      timing_semantics='raw completion microbenchmark; excludes model load and L2 simulation')
                        f.write(json.dumps(result)+'\n'); f.flush()


if __name__=='__main__':
    main()
