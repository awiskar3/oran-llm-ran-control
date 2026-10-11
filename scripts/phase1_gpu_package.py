#!/usr/bin/env python3
"""Export a reproducible, immutable inference snapshot, excluding live L2 prefixes."""
import argparse
import gzip
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from oranllm.provenance import digest, file_hash

L1 = ['gemma3-12b', 'phi4-14b', 'tele-llama3-8b', 'llama3-8b']
L2 = ['llama3.2-1b', 'llama3.2-1b-tele', 'gemma2-2b', 'gemma2-2b-oransight', 'gemma2-2b-tele', 'phi3.5-mini', 'phi3.5-mini-oransight', 'qwen3-4b', 'qwen2.5-7b', 'qwen2.5-7b-oransight', 'llama3.1-8b', 'llama3.1-8b-oransight', 'qwen3-4b-thinking', 'qwen3-8b', 'gemma3-4b', 'gemma3-12b', 'phi4-14b', 'tele-llama3-8b', 'llama3-8b']


def assignments(include_l2, include_l1=False):
    # A later L2 release must not start duplicate L1 runs in a new output version.
    return {'1': L1 if include_l1 or not include_l2 else [], '2': L2}


def dataset(path, count):
    rows = [json.loads(s) for s in path.read_text().splitlines() if s.strip()]
    if len(rows) != count or len({r['id'] for r in rows}) != count:
        raise ValueError('Only complete unique datasets may be handed off')
    return dict(path=str(path.relative_to(ROOT)), n=count, canonical_sha256=digest(rows),
                file_sha256=file_hash(path))


def archive(files):
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode='wb', mtime=0, filename='') as zipped:
        with tarfile.open(fileobj=zipped, mode='w', format=tarfile.PAX_FORMAT) as tar:
            for name, body in sorted(files.items()):
                info = tarfile.TarInfo(name)
                info.size = len(body)
                info.mode = 0o644
                info.mtime = 0
                tar.addfile(info, io.BytesIO(body))
    return buffer.getvalue()


def write_once(path, payload):
    if path.exists() and path.read_bytes() != payload:
        raise ValueError('Immutable handoff already exists with different bytes: ' + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(payload)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', required=True)
    parser.add_argument('--include-l2', action='store_true')
    parser.add_argument('--include-l1', action='store_true', help='Explicitly include unfinished L1 when no worker has started older releases')
    parser.add_argument('--models', help='Comma-separated subset of assigned model keys for a focused supplemental release')
    parser.add_argument('--levels', default='1,2', help='Comma-separated task levels to include for --models')
    parser.add_argument('--log-verbosity', type=int, choices=(3,4), default=4,
                        help='Verbosity 3 is for reviewed Tele template runs with NVIDIA PID telemetry')
    args = parser.parse_args()
    if not args.version.replace('-', '').replace('_', '').isalnum():
        parser.error('Version must be a simple directory name')
    names = set()
    for folder, patterns in [('src', ('*.py',)), ('scripts', ('*.py',)),
                             ('configs', ('*.yaml', '*.jinja'))]:
        for pattern in patterns:
            names.update(str(p.relative_to(ROOT)) for p in (ROOT / folder).rglob(pattern))
    names.update(['sim/oran-kpm-scenario.cc', 'sim/oran-kpm-scenario-v2.cc',
                  'reports/phase1/model_manifest.json', 'reports/phase1_benchmark_plan.md',
                  'TODO_PHASE1_GPU.md', 'data/phase1/l1_v2.jsonl',
                  'reports/phase1/gpu_recovery_20261010.md',
                  'reports/phase1/gpt_evaluation_handoff.md',
                  'reports/phase1/gpu_v5_tele_handoff.md',
                  'reports/phase1/gpu_v5_2_tele_handoff.md',
                  'configs/phase1_gpu_requirements.txt'])
    datasets = {'1': dataset(ROOT / 'data/phase1/l1_v2.jsonl', 600), '2': None}
    if args.include_l2:
        datasets['2'] = dataset(ROOT / 'data/phase1/l2_v2.jsonl', 240)
        names.add('data/phase1/l2_v2.jsonl')
    models = json.loads((ROOT / 'reports/phase1/model_manifest.json').read_text())
    assigned=assignments(args.include_l2,args.include_l1)
    if args.models:
        selected=set(args.models.split(','))
        try: levels={str(int(value)) for value in args.levels.split(',')}
        except ValueError: parser.error('--levels must be comma-separated 1 and/or 2')
        if not levels or not levels <= {'1','2'}: parser.error('--levels must contain 1 and/or 2')
        known={model for values in assigned.values() for model in values}
        if not selected or not selected <= known: parser.error('--models must be assigned in this release')
        assigned={level:[model for model in values if level in levels and model in selected]
                  for level,values in assigned.items()}
    spec = dict(version=args.version,
                hardware_binding_version=1,
                serving_overrides=dict(cache_ram_mib=0, log_verbosity=args.log_verbosity),
                source_git_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                llama_cpp_commit_prefix='7fe450e19', datasets=datasets,
                gpu_models=assigned, models=models,
                files_sha256={name: file_hash(ROOT / name) for name in sorted(names)},
                protocol=dict(context=8192, temperature=0, seed=1234, threads=6,
                              l1_max_tokens=128, l2_max_tokens=1024, prompt_variant=0),
                simulation_owner='Mac phase1-benchmark; worker returns unscored L2 proposals',
                l2_state='READY' if args.include_l2 else 'WAIT_FOR_FULL_VALIDATED_240_CASE_DATASET')
    envelope = json.dumps(dict(manifest=spec, sha256=digest(spec)), indent=2).encode() + b'\n'
    files = {name: (ROOT / name).read_bytes() for name in names}
    files['data/phase1/gpu_handoff_manifest.json'] = envelope
    payload = archive(files)
    target = ROOT / 'handoff' / args.version
    write_once(target / 'manifest.json', envelope)
    write_once(target / 'phase1_gpu_snapshot.tar.gz', payload)
    write_once(target / 'SHA256SUMS', (file_hash(target / 'phase1_gpu_snapshot.tar.gz') +
               '  phase1_gpu_snapshot.tar.gz\n' + file_hash(target / 'manifest.json') + '  manifest.json\n').encode())
    print(json.dumps(dict(version=args.version, handoff_sha256=digest(spec),
                         archive_sha256=file_hash(target / 'phase1_gpu_snapshot.tar.gz'),
                         bytes=len(payload), l2_state=spec['l2_state']), indent=2))


if __name__ == '__main__':
    main()
