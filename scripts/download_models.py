#!/usr/bin/env python3
"""Download the GGUF weights listed in configs/models.yaml (skips ones already present)."""
import argparse
import os

import yaml
from huggingface_hub import hf_hub_download


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/models.yaml")
    ap.add_argument("--only", default=None, help="comma-separated model keys")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    model_dir = os.path.expanduser(cfg["model_dir"])
    os.makedirs(model_dir, exist_ok=True)
    only = set(args.only.split(",")) if args.only else None
    for key, m in cfg["models"].items():
        if "file" not in m:  # API models (provider: anthropic) have nothing to download
            continue
        if only and key not in only:
            continue
        dest = os.path.join(model_dir, m["file"])
        if os.path.exists(dest):
            print(f"[skip] {key}")
            continue
        print(f"[get ] {key} <- {m['repo']}/{m['file']}", flush=True)
        hf_hub_download(m["repo"], m["file"], local_dir=model_dir)
    print("done")


if __name__ == "__main__":
    main()
