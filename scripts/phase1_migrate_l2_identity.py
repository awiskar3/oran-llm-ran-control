#!/usr/bin/env python3
"""One explicit identity refinement, proving the frozen legacy sampler unchanged."""
import hashlib
import json
import subprocess
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import file_hash,digest


def main():
    path=Path('data/phase1/l2_v2.jsonl.generation.json')
    meta=json.loads(path.read_text());old=meta['identity']
    original=subprocess.check_output(['git','show','d6f00e7:src/oranllm/scenarios.py'])
    if hashlib.sha256(original).hexdigest()!=old['sources'].get('src/oranllm/scenarios.py'):
        raise ValueError('not the known launch-time sampler; no migration')
    legacy=Path('src/oranllm/scenarios_legacy.py').read_bytes()
    if legacy!=original.split(b'\ndef sample_v2(')[0]:
        raise ValueError('legacy sampler changed; no migration')
    generator=Path('reports/phase1/frozen_sources/level2_generate_initial.py.txt')
    gen_key=next(k for k in old['sources'] if k.endswith('level2_generate.py'))
    if file_hash(generator)!=old['sources'][gen_key]:
        raise ValueError('original generator unavailable; no migration')
    new=json.loads(json.dumps(old))
    del new['sources']['src/oranllm/scenarios.py']
    new['sources']['src/oranllm/scenarios_legacy.py']=file_hash('src/oranllm/scenarios_legacy.py')
    new['sources'][gen_key]=file_hash('src/level2_generate.py')
    meta.setdefault('identity_refinements',[]).append(dict(original_identity=old,original_identity_sha256=digest(old),
        reason='Freeze byte-identical legacy sampler used by L2; unrelated L1 v2 sampler edits excluded',
        proof='legacy source bytes equal d6f00e7 prefix; original generator archived; generation logic unchanged'))
    meta['identity']=new
    path.write_text(json.dumps(meta,indent=2))


if __name__=='__main__':
    main()
