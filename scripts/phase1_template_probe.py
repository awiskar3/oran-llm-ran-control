#!/usr/bin/env python3
"""Inspect actual fallback rendering on independent, non-benchmark instructions."""
import datetime
import json
import sys
from pathlib import Path
import requests
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.llm import LocalModel,load_registry
from oranllm.provenance import file_hash


def main():
    rows=[];specs=load_registry();instruction='Reply with exactly the number 1.'
    for key in ('llama3.2-1b-tele','gemma2-2b-tele'):
        stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        spec=specs[key]
        with LocalModel(spec,ctx=2048,log_dir=str(Path('results/phase1/template_probe/server_logs')/stamp)) as model:
            props=requests.get(model.url+'/props',timeout=30);props.raise_for_status()
            applied=requests.post(model.url+'/apply-template',json=dict(messages=[dict(role='user',content=instruction)],add_generation_prompt=True),timeout=30)
            applied.raise_for_status()
            chat=model.chat(instruction,max_tokens=8)
            raw=requests.post(model.url+'/completion',json=dict(prompt=instruction+'\n',n_predict=8,temperature=0,seed=1234),timeout=60)
            raw.raise_for_status()
            rows.append(dict(model=key,artifact_sha256=file_hash(spec['path']),actual_properties=props.json(),
                             rendered_default_prompt=applied.json(),independent_instruction=instruction,
                             default_chat_reply=chat,documented_newline_reply=raw.json(),
                             purpose='Serving-contract diagnostic, not a scored benchmark or basis for choosing a better prompt.'))
        Path('reports/phase1/template_probe.json').write_text(json.dumps(rows,indent=2))


if __name__=='__main__':
    main()
