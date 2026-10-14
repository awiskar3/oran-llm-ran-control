#!/usr/bin/env python3
"""Validate CUDA inference receipts, preserve raw results, and score L2 on Mac."""
import argparse
import json
import os
import shutil
from pathlib import Path
from phase1_gpu_worker import ROOT, load, verify, cuda_log_summary
from oranllm.provenance import digest, file_hash, experiment_lock

REVIEWED_CUDAFIX_SHA256 = '4f23edd695a6133e967f3e1ef4ae1f9753c2311b11ed1c09d6c2526083225353'


def receipt_evidence(receipt, spec, identity, transfer):
    if receipt.get('smoke') or receipt.get('n') != (600 if receipt['level'] == 1 else 240):
        raise ValueError('Only full worker experiments may be imported')
    if receipt['model'] not in spec['gpu_models'][str(receipt['level'])]:
        raise ValueError('Unassigned model in transfer')
    serving = identity['serving']
    expected_verbosity = spec.get('serving_overrides', {}).get('log_verbosity', 4)
    tele_exception = receipt.get('serving_exception', {})
    tele_rule = tele_exception.get('rule') == 'televerb3-smi-v1'
    if tele_rule:
        if (receipt['model'] not in {'llama3.2-1b-tele', 'gemma2-2b-tele', 'tele-llama3-8b'} or
                receipt.get('cuda_evidence_rule') != 'nvidia-smi-process-vram-v1' or
                receipt.get('log_verbosity') != 3):
            raise ValueError('Unapproved or inconsistent Tele verbosity exception')
        expected_verbosity = 3
    if (serving.get('remote') or serving.get('model_override') or
            serving.get('server_sha256') != receipt['server_sha256'] or
            str(serving.get('ngl')) != str(receipt['ngl']) or
            serving.get('threads') != 6 or receipt.get('threads') != 6 or receipt['ngl'] <= 0 or
            spec['llama_cpp_commit_prefix'] not in receipt['server_version'] or
            receipt['worker_source_sha256'] != spec['files_sha256']['scripts/phase1_gpu_worker.py'] or
            receipt.get('tier') != 'NVIDIA-CUDA-single-stream' or not receipt['hardware'].get('gpus') or
            receipt.get('log_verbosity',4) != expected_verbosity):
        raise ValueError('Worker serving/hardware/source evidence mismatch')
    evidence = receipt.get('cuda_log_evidence')
    if not isinstance(evidence, list) or not evidence:
        raise ValueError('Missing CUDA evidence')
    for entry in evidence:
        for key in ('log', 'runtime'):
            target = (transfer / entry[key]).resolve()
            if not target.is_relative_to(transfer.resolve()) or file_hash(target) != entry['sha256' if key == 'log' else 'runtime_sha256']:
                raise ValueError('CUDA evidence file hash/path mismatch')
        runtime = json.loads((transfer / entry['runtime']).read_text())
        command = runtime['command']
        if runtime['model'] != receipt['model'] or command[command.index('-ngl') + 1] != str(receipt['ngl']):
            raise ValueError('CUDA evidence belongs to another launch')
        for flag,value in (('-c','8192'),('-t','6'),('-np','1')):
            if flag not in command or command[command.index(flag)+1] != value:
                raise ValueError('CUDA runtime command violates frozen serving protocol')
        body=(transfer / entry['log']).read_text(errors='replace')
        rule = entry.get('evidence_rule', 'cuda-positive-offload-v2')
        if rule == 'nvidia-smi-compute-pid-v1':
            process = runtime.get('cuda_process_evidence', {})
            if (receipt.get('log_verbosity') != 3 or entry.get('offloaded_layers') is not None or
                    process.get('method') != 'nvidia-smi-compute-pid' or
                    process.get('server_pid') != runtime.get('process_id') or
                    process.get('process_memory_mib', 0) <= 0 or
                    entry.get('cuda_process_evidence') != process):
                raise ValueError('NVIDIA process-memory evidence does not bind the live llama-server')
        elif rule == 'nvidia-smi-process-vram-v1':
            if (not tele_rule or receipt.get('log_verbosity') != 3 or
                    entry.get('offloaded_layers') is not None):
                raise ValueError('Process-VRAM evidence is allowed only for the documented Tele exception')
            samples_path = (transfer / entry['samples_file']).resolve()
            if (not samples_path.is_relative_to(transfer.resolve()) or
                    file_hash(samples_path) != entry.get('samples_sha256')):
                raise ValueError('GPU sample file hash/path mismatch')
            samples = [json.loads(line) for line in samples_path.read_text().splitlines() if line.strip()]
            matched = [sample for sample in samples
                       if sample.get('command') == command and sample.get('used_mib', 0) > 0]
            pids = sorted({sample.get('pid') for sample in matched})
            uuids = sorted({sample.get('gpu_uuid') for sample in matched})
            maximum = max((sample.get('used_mib', 0) for sample in matched), default=0)
            if (not matched or len(matched) != entry.get('samples') or
                    pids != entry.get('pids') or uuids != [entry.get('gpu_uuid')] or
                    maximum != entry.get('max_process_vram_mib') or
                    any(not isinstance(pid, int) or pid <= 0 for pid in pids)):
                raise ValueError('GPU sample count, process, memory, or device differs from receipt')
        else:
            summary = cuda_log_summary(body)
            if summary['offloaded_layers'] != entry.get('offloaded_layers', 0):
                raise ValueError('CUDA receipt disagrees with actual positive offload log')
            for key in ('cuda_model_buffer_mib', 'cuda0_model_buffer_mib'):
                if key in entry and entry[key] != summary['cuda_model_buffer_mib']:
                    raise ValueError('CUDA receipt allocation disagrees with actual log')


def copy_once(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and file_hash(source) != file_hash(destination):
        raise ValueError('Existing artifact differs; refusing overwrite: ' + str(destination))
    if not destination.exists():
        shutil.copyfile(source, destination)


def verify_hardware_profile(source, receipt, spec):
    if not spec.get('hardware_binding_version'):
        return None  # Frozen gpu-v1 captures hardware at completion; never rewrite it.
    profile=Path(str(source)+'.hardware.json')
    expected=dict(hardware=receipt['hardware'],server_sha256=receipt['server_sha256'],
                  ngl=receipt['ngl'],threads=6,log_verbosity=receipt.get('log_verbosity',4),handoff_sha256=receipt['handoff_sha256'])
    if spec.get('serving_overrides'):
        expected['serving_overrides'] = spec['serving_overrides']
    if receipt.get('serving_exception'):
        expected['serving_exception'] = receipt['serving_exception']
    if file_hash(profile)!=receipt['hardware_profile_sha256'] or json.loads(profile.read_text())!=expected:
        raise ValueError('CUDA hardware profile does not bind this receipt')
    return profile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--transfer-root', type=Path, required=True)
    parser.add_argument('--version', required=True)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    os.chdir(ROOT)
    # Set before importing simulator code; CUDA worker does not determine scoring.
    os.environ.update(PHASE1_SIM='1', NS3_DIR=str(ROOT / '.phase1_runtime/ns-3-dev'),
                      SIM_SOURCE=str(ROOT / 'sim/oran-kpm-scenario-v2.cc'),
                      SIM_CACHE_DIR=str(ROOT / 'data/phase1/sim_cache_corrected'))
    from phase1_evaluate import simulate_complete
    from phase1_postprocess import verify_result, verify_answers
    from oranllm import sim
    expected = json.loads((ROOT / 'handoff' / args.version / 'manifest.json').read_text())
    supplied = json.loads((args.transfer_root / 'data/phase1/gpu_handoff_manifest.json').read_text())
    if supplied != expected or digest(expected['manifest']) != expected['sha256']:
        raise ValueError('Transfer is not a released local handoff manifest')
    spec = expected['manifest']
    count = 0
    for receipt_path in sorted(args.transfer_root.rglob('*.jsonl.receipt.json')):
        receipt = json.loads(receipt_path.read_text())
        if receipt.get('smoke'):
            continue
        level, model = receipt['level'], receipt['model']
        entry = spec['datasets'][str(level)]
        if entry is None:
            raise ValueError('L2 not released in this version')
        items = load(ROOT / entry['path'])
        source = Path(str(receipt_path).removesuffix('.receipt.json'))
        verify(source, items, level, model, spec, receipt=receipt)
        identity = json.loads(Path(str(source) + '.meta.json').read_text())['identity']
        receipt_evidence(receipt, spec, identity, args.transfer_root)
        workaround = None
        workaround_note = None
        tele_note = None
        if receipt.get('cuda_evidence_rule') == 'nvidia-smi-process-vram-v1':
            tele_note = Path(str(source) + '.televerb3_note.json')
            if (not tele_note.is_file() or json.loads(tele_note.read_text()) !=
                    receipt.get('serving_exception')):
                raise ValueError('Tele serving-exception note does not match the receipt')
            workaround = args.transfer_root / 'diagnostics/worker_televerb3.py'
            if not workaround.is_file():
                raise ValueError('Missing Tele verbosity-3 evidence wrapper source')
        if any(e.get('evidence_rule') == 'cudafix-v1' for e in receipt['cuda_log_evidence']):
            workaround = args.transfer_root / 'diagnostics/worker_cudafix.py'
            workaround_note = Path(str(source) + '.cudafix_note.json')
            if file_hash(workaround) != REVIEWED_CUDAFIX_SHA256 or not workaround_note.is_file():
                raise ValueError('Return the exact independently reviewed CUDA wrapper and its note')
        hardware_profile=verify_hardware_profile(source,receipt,spec)
        archive = ROOT / 'results/phase1/gpu_imports' / args.version / f'ngl{receipt["ngl"]}' / f'l{level}' / model
        transfer_provenance_path = args.transfer_root / 'source_provenance.json'
        transfer_provenance = None
        if transfer_provenance_path.is_file():
            transfer_provenance = json.loads(transfer_provenance_path.read_text())
            copy_once(transfer_provenance_path, archive / 'source_provenance.json')
        for path in (source, Path(str(source) + '.meta.json'), receipt_path):
            copy_once(path, archive / path.name)
        if hardware_profile is not None:
            copy_once(hardware_profile,archive/hardware_profile.name)
        if workaround is not None:
            if workaround_note is not None:
                copy_once(workaround, archive / 'diagnostics/worker_cudafix.py')
                copy_once(workaround_note, archive / workaround_note.name)
            else:
                copy_once(workaround, archive / 'diagnostics/worker_televerb3.py')
        if tele_note is not None:
            copy_once(tele_note, archive / tele_note.name)
        for evidence in receipt['cuda_log_evidence']:
            for key in ('log', 'runtime', 'samples_file'):
                if key not in evidence:
                    continue
                copy_once(args.transfer_root / evidence[key], archive / evidence[key])
        target = ROOT / f'results/phase1/l{level}_v2/{model}.jsonl'
        gpu_sidecar = Path(str(target) + '.gpu.json')
        with experiment_lock(target):
            if target.exists():
                recoverable_raw = not gpu_sidecar.exists() and file_hash(target) == file_hash(source)
                if not recoverable_raw and (not gpu_sidecar.exists() or json.loads(gpu_sidecar.read_text())['worker_receipt'] != receipt):
                    raise ValueError('Existing primary result has different ownership/receipt; preserve it')
            else:
                copy_once(source, target)
            copy_once(Path(str(source) + '.meta.json'), Path(str(target) + '.meta.json'))
            scoring = dict(binary_sha256=file_hash(sim.binary()), source_sha256=file_hash(os.environ['SIM_SOURCE']),
                           cache_namespace=os.environ['SIM_CACHE_DIR']) if level == 2 else None
            record = dict(worker_receipt=receipt, raw_archive=str(archive.relative_to(ROOT)), handoff_version=args.version,
                          simulation=scoring, source_git_commit=spec['source_git_commit'])
            if transfer_provenance is not None:
                record['transfer_provenance'] = transfer_provenance
            if gpu_sidecar.exists() and json.loads(gpu_sidecar.read_text()) != record:
                raise ValueError('Scoring identity changed; refusing incompatible resume')
            gpu_sidecar.write_text(json.dumps(record, indent=2) + '\n')
            if level == 2:
                simulate_complete(target, items, args.workers)
            verify_result(target, items, level)
            verify_answers(target, items, level)
            print('IMPORTED', level, model, flush=True)
            count += 1
    if not count:
        raise ValueError('No full worker experiments found')


if __name__ == '__main__':
    main()
