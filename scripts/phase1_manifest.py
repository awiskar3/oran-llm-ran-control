#!/usr/bin/env python3
"""Freeze source/data/model evidence without altering external worktrees."""
import argparse
import gzip
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path
import pandas as pd
import requests
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import digest,file_hash,revision


def l0():
    root=Path('data/phase1');source=Path('data/level0/ORANBench/data/train-00000-of-00001.parquet')
    metadata=Path('data/level0/ORANBench/.cache/huggingface/download/data/train-00000-of-00001.parquet.metadata').read_text().splitlines()
    source_hash=file_hash(source)
    if source_hash!=metadata[1]:
        raise ValueError('Downloaded parquet differs from recorded HF LFS digest')
    items=[json.loads(s) for s in (root/'l0_subset.jsonl').read_text().splitlines()]
    original=pd.read_parquet(source).reset_index().rename(columns={'index':'qid'})
    sampled=pd.concat([g.sample(150,random_state=0) for _,g in original.groupby('difficulty')]).sort_values('qid')
    if digest(json.loads(sampled.to_json(orient='records')))!=digest(items):
        raise ValueError('Frozen L0 subset does not match the declared sampling rule')
    url=f'https://huggingface.co/datasets/prnshv/ORANBench/raw/{metadata[0]}/README.md'
    response=requests.get(url,timeout=60);response.raise_for_status()
    card=Path('reports/phase1/external_source/oranbench_source_card.md');card.write_text(response.text)
    manifest=dict(source_repo='prnshv/ORANBench',source_revision=metadata[0],source_file=str(source),
                  source_sha256=source_hash,source_card_url=url,source_card_sha256=file_hash(card),
                  subset_sha256=file_hash(root/'l0_subset.jsonl'),dataset_identity=digest(items),
                  n=len(items),seed=0,per_difficulty=150,qids=[r['qid'] for r in items],
                  selection='pandas groupby difficulty; sample 150 without replacement, random_state=0; sort qid',
                  git_commit=revision())
    (root/'l0_manifest.json').write_text(json.dumps(manifest,indent=2))


def simulator():
    source=Path('.phase1_runtime/ns-3-dev');patch=Path('reports/phase1/frozen_sources/nr_worktree.patch')
    patch_text=subprocess.check_output(['git','-C',str(Path.home()/'projects/ns-3-dev/contrib/nr'),'diff'],text=True)
    if patch.exists() and patch.read_text()!=patch_text:
        raise ValueError('External NR diff changed; refusing to replace the frozen patch')
    if not patch.exists():
        patch.write_text(patch_text)
    changed=['helper/grid-scenario-helper.cc','helper/grid-scenario-helper.h','examples/cttc-nr-demo.cc']
    for name in changed:
        if file_hash(source/'contrib/nr'/name)!=file_hash(Path.home()/'projects/ns-3-dev/contrib/nr'/name):
            raise ValueError('External source changed since the isolated copy; retain copy as authoritative')
    excluded={'build','cmake-cache','.git','__pycache__','.vscode','.idea'}
    files=[p for p in source.rglob('*') if p.is_file() and not any(c in excluded for c in p.relative_to(source).parts)
           and not p.name.startswith('.lock') and not p.name.endswith('.log')]
    hashes={str(p.relative_to(source)):file_hash(p) for p in sorted(files)}
    archive=Path('data/phase1/simulator_source_v2.tar.gz')
    # The archive is reproducible by content: normalize owner and timestamps.
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w',dereference=True) as tar:
        for path in sorted(files):
            info=tar.gettarinfo(str(path),arcname='ns-3-dev/'+str(path.relative_to(source)))
            info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
            with path.open('rb') as stream:
                tar.addfile(info,stream)
    compressed=gzip.compress(buffer.getvalue(),mtime=0)
    if archive.exists() and archive.read_bytes()!=compressed:
        raise ValueError('Refusing to replace a frozen simulator source archive')
    if not archive.exists():
        archive.write_bytes(compressed)
    Path('reports/phase1/simulator_source_manifest.json').write_text(json.dumps(dict(
        source_files=hashes,source_tree_sha256=digest(hashes),source_archive=str(archive),
        archive_sha256=file_hash(archive),nr_local_patch_sha256=file_hash(patch),git_commit=revision(),
        note='The NR working tree contains pre-existing GridScenarioHelper mobility support and example edits; archive captures exact compiled source, not only upstream commit IDs.'),indent=2))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--kind',choices=('l0','simulator'),required=True)
    args=ap.parse_args();(l0 if args.kind=='l0' else simulator)()


if __name__=='__main__':
    main()
