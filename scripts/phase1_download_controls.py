#!/usr/bin/env python3
"""Download feasible public controls into this worktree; pin artifact hashes."""
import os
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
import json
from pathlib import Path
from huggingface_hub import hf_hub_download, model_info

SPECS=[('Qwen/Qwen3-8B-GGUF','Qwen3-8B-Q4_K_M.gguf')]


def main():
    target=Path('data/phase1/models')
    target.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for repo,file in SPECS:
        revision=model_info(repo).sha
        path=hf_hub_download(repo,file,revision=revision,local_dir=target)
        manifest.append(dict(repo=repo,file=file,revision=revision,path=path))
    (target/'downloads.json').write_text(json.dumps(manifest,indent=2))


if __name__=='__main__':
    main()
