#!/usr/bin/env python3
"""Freeze the upstream interface documentation used for Tele serving."""
import json
import sys
from pathlib import Path
import requests
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import file_hash

SOURCES=[('AliMaatouk/Llama-3.2-1B-Tele-it','3fea4212e522f4aa43c64178eae871e3739a8cb4'),
         ('AliMaatouk/Gemma-2-2B-Tele-it','7a2ad1233280158421ab28e3e652f2628d64d14c'),
         ('AliMaatouk/LLama-3-8B-Tele-it','a472c3923d6ca0e7e1b6dce68e6ff8e9f0fe480b')]


def main():
    root=Path('reports/phase1/external_source');rows=[]
    for repo,revision in SOURCES:
        url=f'https://huggingface.co/{repo}/raw/{revision}/README.md'
        response=requests.get(url,timeout=60);response.raise_for_status()
        if '\\n' not in response.text or 'instruction' not in response.text.lower():
            raise ValueError('Pinned source no longer supports the stated interface')
        path=root/(repo.split('/')[-1]+'_card.md')
        if path.exists() and path.read_text()!=response.text:
            raise ValueError('Refusing to replace a frozen model card')
        if not path.exists():
            path.write_text(response.text)
        rows.append(dict(repo=repo,revision=revision,url=url,path=str(path),sha256=file_hash(path),
                         role='Evidence for documented single instruction plus newline interface; not weight provenance'))
    (root/'tele_interface_sources.json').write_text(json.dumps(rows,indent=2)+'\n')
    print('Frozen',len(rows),'pinned interface model cards')


if __name__=='__main__':
    main()
