#!/usr/bin/env python3
"""Download assigned GGUF artifacts and require exact frozen hashes."""
import argparse
import json
import shutil
from pathlib import Path
from phase1_gpu_worker import check_manifest
from oranllm.provenance import file_hash


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--models', required=True, help='Comma-separated assigned model keys')
    parser.add_argument('--model-dir', type=Path, default=Path('~/llm/models'))
    args = parser.parse_args()
    spec = check_manifest()
    assigned = set(sum(spec['gpu_models'].values(), []))
    models = {row['model']: row for row in spec['models']}
    destination = args.model_dir.expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    from huggingface_hub import hf_hub_download
    for key in args.models.split(','):
        if key not in assigned:
            raise ValueError('Model not assigned to worker: ' + key)
        model = models[key]
        config = model['configuration']
        target = destination / config['file']
        if target.exists():
            if file_hash(target) != model['artifact_sha256']:
                raise ValueError('Existing artifact has wrong bytes; preserve it and select another model directory')
            print(key, 'verified existing artifact', flush=True)
            continue
        downloaded = Path(hf_hub_download(config['repo'], config['file'],
                          revision=model.get('upstream_revision') or 'main'))
        if file_hash(downloaded) != model['artifact_sha256']:
            raise ValueError('Downloaded artifact differs from frozen SHA; obtain the exact original artifact/revision')
        temporary = destination / (config['file'] + '.partial')
        shutil.copyfile(downloaded, temporary)
        if file_hash(temporary) != model['artifact_sha256']:
            raise ValueError('Artifact copy checksum mismatch')
        temporary.replace(target)
        Path(str(target) + '.download.json').write_text(json.dumps(dict(model=key,
            repo=config['repo'], requested_revision=model.get('upstream_revision') or 'main',
            artifact_sha256=model['artifact_sha256'], resolved_cache_path=str(downloaded)), indent=2) + '\n')
        print(key, 'downloaded and verified', flush=True)


if __name__ == '__main__':
    main()
