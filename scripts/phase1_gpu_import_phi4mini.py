#!/usr/bin/env python3
"""Validate and score collaborator-added Phi-4-mini as a separate exploratory control."""
import argparse
import hashlib
import json
import os
import tarfile
from pathlib import Path

from phase1_gpu_worker import ROOT, check_dataset, load, verify
from phase1_gpu_import import copy_once, receipt_evidence, verify_hardware_profile
from oranllm.provenance import digest, file_hash, experiment_lock

KEY = 'phi4-mini'
REVISION = '7ff82c2aaa4dde30121698a973765f39be5288c0'
ARTIFACT_SHA256 = '01999f17c39cc3074afae5e9c539bc82d45f2dd7faa3917c66cbef76fce8c0c2'
CONFIGURATION = dict(family='general', repo='bartowski/microsoft_Phi-4-mini-instruct-GGUF',
                     file='microsoft_Phi-4-mini-instruct-Q4_K_M.gguf', key=KEY)
NOTE = ('phi4-mini is not part of the gpu-v4 handoff; added by the laptop owner on 2026-10-14 via '
        'diagnostics/worker_phi4mini.py (in-memory spec + registry entry only; frozen files unmodified). '
        f'GGUF {CONFIGURATION["repo"]}@{REVISION} {CONFIGURATION["file"]} sha256 {ARTIFACT_SHA256}, native chat template. '
        'Unpaired general reference (no O-RAN/telecom fine-tune). All serving and evaluation rules unchanged.')


def verify_archive(archive, internal_manifest, expected_sha256):
    if file_hash(archive) != expected_sha256:
        raise ValueError('Phi-4-mini archive SHA256 mismatch')
    lines = internal_manifest.read_text().splitlines()
    with tarfile.open(archive, 'r:gz') as bundle:
        members = {member.name: member for member in bundle.getmembers() if member.isfile()}
        for line in lines:
            sha, relpath = line.split(None, 1)
            if Path(relpath).is_absolute() or '..' in Path(relpath).parts or relpath not in members:
                raise ValueError('Unsafe or missing path in Phi-4-mini file manifest')
            payload = bundle.extractfile(members[relpath]).read()
            if hashlib.sha256(payload).hexdigest() != sha:
                raise ValueError('Phi-4-mini internal file hash mismatch: '+relpath)


def extended_spec(base):
    spec = json.loads(json.dumps(base))
    for level in ('1', '2'):
        spec['gpu_models'][level] = spec['gpu_models'][level] + [KEY]
    spec['models'] = spec['models'] + [dict(model=KEY, status='available', configuration=CONFIGURATION,
        artifact_sha256=ARTIFACT_SHA256, quantization='Q4_K_M', upstream_revision=REVISION,
        collaborator_addition=NOTE)]
    return spec


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--transfer-root', type=Path, required=True,
                        help='Root extracted from the untouched collaborator archive')
    parser.add_argument('--level', type=int, choices=(1, 2), required=True)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--archive-sha256', required=True)
    args = parser.parse_args()
    os.chdir(ROOT)
    simulator = None
    simulator_identity = None
    if args.level == 2:
        os.environ.update(PHASE1_SIM='1', NS3_DIR=str(ROOT/'.phase1_runtime/ns-3-dev'),
            SIM_SOURCE=str(ROOT/'sim/oran-kpm-scenario-v2.cc'),
            SIM_CACHE_DIR=str(ROOT/'data/phase1/sim_cache_corrected'))
        from oranllm import sim as simulator
        # phase1_postprocess imports phase1_evaluate (and therefore sim) during
        # receipt validation, so bind the pinned runtime before calling verify.
        simulator.NS3_DIR = os.environ['NS3_DIR']
        simulator.CACHE_DIR = os.environ['SIM_CACHE_DIR']
        build = json.loads((ROOT/'reports/phase1/simulator_build.json').read_text())
        if (file_hash(simulator.binary()) != build['binary_sha256'] or
                file_hash(os.environ['SIM_SOURCE']) != build['source_sha256']):
            raise ValueError('Pinned Phase 1 simulator binary/source does not match its build record')
        simulator_identity = dict(binary_sha256=file_hash(simulator.binary()),
            source_sha256=file_hash(os.environ['SIM_SOURCE']), cache_namespace=simulator.CACHE_DIR)
    archive_dir = ROOT/'results/phase1/gpu_imports/gpu-v4-phi4mini/transfers/f53026cf'
    archive_name = f'phi4-mini_l{args.level}_ngl99.tar.gz'
    verify_archive(archive_dir/archive_name,
                   archive_dir/f'phi4-mini_l{args.level}_ngl99.files.sha256',
                   args.archive_sha256)
    transfer = args.transfer_root.resolve() / 'worker/gpu-v4-phi4mini'
    base_envelope = json.loads((ROOT/'handoff/gpu-v4/manifest.json').read_text())
    base = base_envelope['manifest']
    if digest(base) != base_envelope['sha256']:
        raise ValueError('Frozen local gpu-v4 manifest is inconsistent')
    supplied = json.loads((transfer/'data/phase1/gpu_handoff_manifest.json').read_text())
    if supplied != base_envelope:
        raise ValueError('Phi-4-mini return is not based on the frozen gpu-v4 snapshot')
    spec = extended_spec(base)
    items = check_dataset(spec, args.level)
    source = transfer/f'results/phase1/gpu_worker/gpu-v4/ngl99/l{args.level}/{KEY}.jsonl'
    receipt_path = Path(str(source)+'.receipt.json')
    receipt = json.loads(receipt_path.read_text())
    note_path = Path(str(source)+'.phi4mini_note.json')
    if json.loads(note_path.read_text()) != {'note': NOTE}:
        raise ValueError('Phi-4-mini addition note differs from the reviewed assignment')
    rows = verify(source, items, args.level, KEY, spec, receipt=receipt)
    identity = json.loads(Path(str(source)+'.meta.json').read_text())['identity']
    receipt_evidence(receipt, spec, identity, transfer)
    hardware_profile = verify_hardware_profile(source, receipt, spec)

    archive = ROOT/'results/phase1/gpu_imports/gpu-v4-phi4mini'/f'ngl{receipt["ngl"]}'/f'l{args.level}'/KEY
    for path in (source, Path(str(source)+'.meta.json'), receipt_path, note_path, hardware_profile):
        copy_once(path, archive/path.name)
    for evidence in receipt['cuda_log_evidence']:
        for key in ('log', 'runtime'):
            copy_once(transfer/evidence[key], archive/evidence[key])

    target_dir = ROOT/'results/phase1/exploratory/phi4-mini'/f'l{args.level}'
    target = target_dir/f'{KEY}.jsonl'
    target_dir.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        copy_once(source, target)
    copy_once(Path(str(source)+'.meta.json'), Path(str(target)+'.meta.json'))
    provenance = dict(kind='exploratory-unpaired-general-reference', model=KEY, level=args.level,
        source_branch='phase1-gpu-results-adhyadesh', transfer_commit='f53026cfa257a09ca895bd7fd94b961f6d46d768',
        archive_sha256=args.archive_sha256, receipt=receipt,
        extended_handoff_sha256=digest(spec), model_artifact_sha256=ARTIFACT_SHA256,
        raw_archive=str(archive.relative_to(ROOT)), source_result_sha256=file_hash(source))
    sidecar = Path(str(target)+'.exploratory.json')
    if sidecar.exists():
        existing = json.loads(sidecar.read_text())
        if any(existing.get(key) != value for key, value in provenance.items()):
            raise ValueError('Existing exploratory result has different provenance')
        provenance = existing
    else:
        sidecar.write_text(json.dumps(provenance, indent=2)+'\n')

    from phase1_postprocess import verify_preserved_inference
    verify_preserved_inference(rows, load(target))
    if args.level == 2:
        from phase1_evaluate import simulate_complete
        from phase1_postprocess import verify_answers
        with experiment_lock(target):
            old_simulator_identity = provenance.get('simulation')
            if old_simulator_identity and old_simulator_identity != simulator_identity:
                current = load(target)
                score_keys = ('value','met','success','robust','gain','n_changed','summary','harm','sim_error')
                for row in current:
                    for key in score_keys:
                        row.pop(key, None)
                target.write_text(''.join(json.dumps(row)+'\n' for row in current))
            simulate_complete(target, items, args.workers)
            verify_answers(target, items, 2)
            scored = load(target)
            if any('success' not in row or row.get('sim_error') for row in scored):
                raise ValueError('Exploratory L2 scoring is incomplete or has simulator errors')
            provenance['simulation'] = simulator_identity
            sidecar.write_text(json.dumps(provenance, indent=2)+'\n')
    print(f'IMPORTED_EXPLORATORY {args.level} {KEY} n={len(rows)}', flush=True)


if __name__ == '__main__':
    main()
