#!/usr/bin/env python3
"""Run frozen, assigned inference on a collaborator host; never run ns-3 there."""
import argparse
import datetime
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from oranllm.provenance import digest, file_hash, experiment_lock

MANIFEST = ROOT / 'data/phase1/gpu_handoff_manifest.json'


def load(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]


def check_manifest(path=MANIFEST):
    envelope = json.loads(path.read_text())
    spec = envelope['manifest']
    if digest(spec) != envelope['sha256']:
        raise ValueError('Handoff manifest checksum mismatch')
    for name, sha in spec['files_sha256'].items():
        target = (ROOT / name).resolve()
        if not target.is_relative_to(ROOT) or file_hash(target) != sha:
            raise ValueError('Frozen handoff file drift: ' + name)
    return spec


def check_dataset(spec, level):
    entry = spec['datasets'].get(str(level))
    if entry is None:
        raise ValueError('Full L2 dataset not published yet; fetch the next handoff version')
    rows = load(ROOT / entry['path'])
    if len(rows) != {1: 600, 2: 240}[level] or digest(rows) != entry['canonical_sha256']:
        raise ValueError('Full frozen dataset membership/hash mismatch')
    if len({row['id'] for row in rows}) != len(rows):
        raise ValueError('Duplicate dataset ID')
    return rows


def hardware():
    result = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total,driver_version',
                             '--format=csv,noheader,nounits'], capture_output=True, text=True, check=True)
    if not result.stdout.strip():
        raise ValueError('No NVIDIA GPU detected')
    return dict(platform=platform.platform(), machine=platform.machine(),
                gpus=result.stdout.strip().splitlines(), cpu_count=os.cpu_count())


def validate_rows(rows, items, level):
    from level1_eval import parse_reply
    from level2_eval import parse_answer
    ids = {item['id']: item for item in items}
    if len({row['id'] for row in rows}) != len(rows) or any(row['id'] not in ids for row in rows):
        raise ValueError('Duplicate or foreign worker answers')
    for row in rows:
        item = ids[row['id']]
        if row.get('parser') != 2 or row.get('max_tokens') != (128 if level == 1 else 1024) or row.get('prompt_variant') != 0:
            raise ValueError('Worker row protocol mismatch')
        if row.get('error'):
            raise ValueError('Unresolved worker execution error')
        if level == 1:
            pred, _ = parse_reply(row['raw'])
            if row.get('pred') != pred or row.get('label') != item['label'] or row.get('correct') != (pred == item['label']):
                raise ValueError('Stored L1 extraction/gold/score mismatch')
        else:
            parsed = parse_answer(row['raw'], item)
            if any(row.get(key) != parsed.get(key) for key in ('valid', 'knobs', 'copies_example')):
                raise ValueError('Stored L2 proposal extraction mismatch')
            if any(key in row for key in ('success', 'gain', 'sim_error')):
                raise ValueError('GPU worker must return unscored L2 proposals')


def verify(path, items, level, model, spec, receipt=None, full=True):
    from phase1_postprocess import verify_identity, verify_model_identity, verify_task_protocol
    verify_identity(path, items)
    models = {row['model']: row for row in spec['models']}
    verify_model_identity(path, models[model])
    verify_task_protocol(path, items, level)
    rows = load(path)
    validate_rows(rows, items, level)
    if full and len(rows) != len(items):
        raise ValueError('Worker result is incomplete')
    if receipt is not None:
        if (receipt['handoff_sha256'] != digest(spec) or receipt['result_sha256'] != file_hash(path)
                or receipt['sidecar_sha256'] != file_hash(Path(str(path) + '.meta.json'))
                or receipt['model'] != model or receipt['level'] != level
                or receipt['dataset_sha256'] != digest(items)):
            raise ValueError('Worker receipt does not bind these answers and protocol')
    return rows


def cuda_log_summary(body):
    """Require positive offload and CUDA evidence, independent of log verbosity."""
    layers = re.findall(r'offloaded\s+(\d+)/(\d+)\s+layers', body)
    positive = [int(n) for n, total in layers if 0 < int(n) <= int(total)]
    buffers = re.findall(r'CUDA\d+\s+model buffer size\s*=\s*([\d.]+)\s+MiB', body)
    allocated = [float(n) for n in buffers if float(n) > 0]
    if not positive or not (allocated or 'ggml_cuda_init' in body):
        raise ValueError('No positive CUDA model allocation/initialization and layer offload evidence')
    return dict(offloaded_layers=max(positive),
                cuda_model_buffer_mib=max(allocated) if allocated else None)


def cuda_evidence(out, model, ngl, verbosity=4):
    """Accept only this model's actual server launches with positive offload."""
    evidence = []
    for runtime in sorted((out / 'server_logs').glob('*/runtime.json')):
        record = json.loads(runtime.read_text())
        command = record.get('command', [])
        if record.get('model') != model:
            continue
        if '-ngl' not in command or command[command.index('-ngl') + 1] != str(ngl):
            raise ValueError('CUDA launch layer count disagrees with worker configuration')
        log = runtime.parent / f'llama-server-{model}.log'
        body = log.read_text(errors='replace')
        summary = cuda_log_summary(body) if verbosity>=4 else None
        process_sample=record.get('cuda_process_evidence')
        if verbosity==3:
            if (not process_sample or process_sample.get('method')!='nvidia-smi-compute-pid' or
                    process_sample.get('server_pid')<=0 or process_sample.get('process_memory_mib',0)<=0):
                raise ValueError('No NVIDIA process-identified GPU allocation evidence')
        evidence.append(dict(log=str(log.relative_to(ROOT)), sha256=file_hash(log),
                             runtime=str(runtime.relative_to(ROOT)), runtime_sha256=file_hash(runtime),
                             evidence_rule='cuda-positive-offload-v2' if summary else 'nvidia-smi-compute-pid-v1',
                             **(summary or dict(offloaded_layers=None,cuda_model_buffer_mib=None)),
                             cuda_process_evidence=process_sample))
    if not evidence:
        raise ValueError('No model-specific CUDA server logs found')
    return evidence


def configure_server_environment(server, ngl, verbosity=4):
    # Set before importing the frozen client: LLAMA_SERVER is initialized at import time.
    for key in list(os.environ):
        if key.startswith('LLAMA_ARG_'):
            os.environ.pop(key)
    os.environ.update(LLAMA_SERVER=str(server), LLM_NGL=str(ngl), LLM_THREADS='6',
                      LLAMA_ARG_LOG_VERBOSITY=str(verbosity), LLAMA_ARG_CACHE_RAM='0',
                      PHASE1_GPU_CAPTURE='1')
    for key in ('PHASE1_SIM', 'LLM_BASE_URL', 'LLM_MODEL_NAME'):
        os.environ.pop(key, None)


def bind_hardware(path, context, server, ngl, spec, verbosity=4):
    """Keep a resumed CUDA result on the same hardware/runtime profile."""
    profile=Path(str(path)+'.hardware.json')
    identity=dict(hardware=context,server_sha256=file_hash(server),ngl=ngl,threads=6,log_verbosity=verbosity,
                  handoff_sha256=digest(spec))
    if spec.get('serving_overrides'):
        identity['serving_overrides'] = spec['serving_overrides']
    if profile.exists():
        if json.loads(profile.read_text()) != identity:
            raise ValueError('Worker hardware/runtime changed; use a new reviewed experiment')
    else:
        if path.exists() and path.stat().st_size:
            raise ValueError('Existing CUDA answers lack a hardware-bound resume profile')
        profile.write_text(json.dumps(identity,indent=2)+'\n')
    return file_hash(profile)


def run(args, spec):
    if args.ngl <= 0:
        raise ValueError('Use a positive fixed CUDA layer count; record CPU-only controls separately')
    if args.model not in spec['gpu_models'][str(args.level)]:
        raise ValueError('Model is not assigned to this GPU worker')
    items = check_dataset(spec, args.level)
    context = hardware()
    server = args.server.expanduser().resolve()
    version = subprocess.run([str(server), '--version'], capture_output=True, text=True, check=True)
    build = version.stdout + version.stderr
    if spec['llama_cpp_commit_prefix'] not in build:
        raise ValueError('Build the pinned llama.cpp commit; use a new reviewed protocol for another version')
    configure_server_environment(server, args.ngl, args.log_verbosity)
    import phase1_evaluate as evaluator
    original = evaluator.registry()
    models = {row['model']: row for row in spec['models']}
    artifact = args.model_dir.expanduser().resolve() / original[args.model]['file']
    if file_hash(artifact) != models[args.model]['artifact_sha256']:
        raise ValueError('Wrong GGUF bytes; do not substitute a similarly named artifact')
    original[args.model] = {**original[args.model], 'path': str(artifact)}
    evaluator.registry = lambda provider_config=None: original
    out = ROOT / 'results/phase1/gpu_worker' / spec['version'] / f'ngl{args.ngl}' / f'l{args.level}'
    if args.smoke:
        # Probe both prompt-length extremes; the full dataset is never shortened for actual runs.
        ordered = sorted(items, key=lambda item: len(evaluator.prompt(item, args.level)))
        items = [ordered[0], ordered[-1]]
        out = out / 'smoke'
    out.mkdir(parents=True, exist_ok=True)
    data = out / 'input.jsonl'
    payload = ''.join(json.dumps(row) + '\n' for row in items)
    if data.exists() and data.read_text() != payload:
        raise ValueError('Worker input changed; use a new version')
    if not data.exists():
        data.write_text(payload)
    path = out / (args.model + '.jsonl')
    with experiment_lock(ROOT / 'results/phase1/.gpu_worker_device'):
        hardware_sha=bind_hardware(path,context,server,args.ngl,spec,args.log_verbosity)
        if path.exists():
            verify(path, items, args.level, args.model, spec, full=False)
        sys.argv = ['phase1_evaluate.py', '--level', str(args.level), '--data', str(data),
                    '--out-dir', str(out), '--models', args.model]
        evaluator.main()
        verify(path, items, args.level, args.model, spec)
        evidence = cuda_evidence(out, args.model, args.ngl,args.log_verbosity)
        receipt = dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            handoff_sha256=digest(spec), model=args.model, level=args.level, n=len(items), smoke=args.smoke,
            dataset_sha256=digest(items), result_sha256=file_hash(path),
            sidecar_sha256=file_hash(Path(str(path) + '.meta.json')),
            worker_source_sha256=file_hash(__file__), hardware=context,
            hardware_profile_sha256=hardware_sha,
            log_verbosity=args.log_verbosity,
            server_sha256=file_hash(server), server_version=build.strip(), ngl=args.ngl, threads=6,
            tier='NVIDIA-CUDA-single-stream', cuda_log_evidence=evidence,
            semantics='Inference only; L2 success requires separate scoring on the pinned Mac simulator.')
        Path(str(path) + '.receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        print(json.dumps(receipt, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', type=Path, default=MANIFEST)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--hardware', action='store_true')
    parser.add_argument('--level', type=int, choices=(1, 2))
    parser.add_argument('--model')
    parser.add_argument('--model-dir', type=Path, default=Path('~/llm/models'))
    parser.add_argument('--server', type=Path)
    parser.add_argument('--ngl', type=int, default=99)
    parser.add_argument('--log-verbosity',type=int,choices=(3,4),default=4,
                        help='Use 3 only for a reviewed single-message Tele template override with NVIDIA PID evidence')
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    os.chdir(ROOT)
    spec = check_manifest(args.manifest)
    if args.hardware:
        print(json.dumps(hardware(), indent=2))
    elif args.check:
        print(json.dumps(dict(version=spec['version'], datasets=spec['datasets'], assigned=spec['gpu_models']), indent=2))
    else:
        if not args.level or not args.model or not args.server:
            parser.error('--level, --model and --server are required for inference')
        run(args, spec)


if __name__ == '__main__':
    main()
