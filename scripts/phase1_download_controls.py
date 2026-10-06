#!/usr/bin/env python3
"""Download feasible public controls into this worktree; pin artifact hashes."""
import os
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
import json
import argparse
import hashlib
from pathlib import Path
from huggingface_hub import hf_hub_download, model_info

SPECS=[('Qwen/Qwen3-8B-GGUF','Qwen3-8B-Q4_K_M.gguf'),
       ('bartowski/google_gemma-3-4b-it-GGUF','google_gemma-3-4b-it-Q4_K_M.gguf'),
       ('bartowski/google_gemma-3-12b-it-GGUF','google_gemma-3-12b-it-Q4_K_M.gguf'),
       ('bartowski/phi-4-GGUF','phi-4-Q4_K_M.gguf'),
       ('mradermacher/LLama-3-8B-Tele-it-GGUF','LLama-3-8B-Tele-it.Q4_K_M.gguf'),
       ('bartowski/Meta-Llama-3-8B-Instruct-GGUF','Meta-Llama-3-8B-Instruct-Q4_K_M.gguf')]


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--extras',action='store_true');args=ap.parse_args()
    target=Path('data/phase1/models')
    target.mkdir(parents=True,exist_ok=True)
    manifest_path=target/('downloads_extra.json' if args.extras else 'downloads.json')
    manifest=json.loads(manifest_path.read_text()) if manifest_path.exists() else []
    for repo,file in (SPECS[1:] if args.extras else SPECS[:1]):
        revision=model_info(repo).sha
        path=hf_hub_download(repo,file,revision=revision,local_dir=target)
        with open(path,'rb') as stream:
            artifact_hash=hashlib.file_digest(stream,'sha256').hexdigest()
        manifest=[r for r in manifest if r['repo']!=repo]
        manifest.append(dict(repo=repo,file=file,revision=revision,path=path,sha256=artifact_hash))
        manifest_path.write_text(json.dumps(manifest,indent=2))


if __name__=='__main__':
    main()
