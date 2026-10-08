#!/usr/bin/env python3
"""Wait for full L2, validate cached scientific evidence, then publish its release."""
import argparse
import datetime
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from phase1_publish_milestone import ROOT, publish, git


def complete_membership(rows):
    from collections import Counter
    return (len(rows) == 240 and len({r['id'] for r in rows}) == 240 and
            Counter(r['env_type'] for r in rows) == dict(congestion=60, coverage=60,
                interference=60, slice_imbalance=60))


def commit_changed(names, message):
    git('add', '--', *names)
    check = subprocess.run(['git', 'diff', '--cached', '--quiet', '--', *names], cwd=ROOT)
    if check.returncode == 1:
        git('commit', '--only', '-m', message, '--', *names)
    elif check.returncode != 0:
        raise RuntimeError('Unable to inspect staged milestone changes')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--wait', action='store_true')
    args = parser.parse_args()
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT / 'src'))
    from oranllm.provenance import experiment_lock, digest, file_hash
    if git('branch', '--show-current').strip() != 'phase1-benchmark':
        raise RuntimeError('Wrong active branch')
    with experiment_lock(ROOT / 'reports/phase1/runtime/publish-l2-milestone'):
        done = ROOT / 'reports/phase1/l2_publication.json'
        if done.exists():
            raise RuntimeError('L2 publication already recorded; review the receipt rather than repeat')
        data = ROOT / 'data/phase1/l2_v2.jsonl'
        def sources():
            return {str(p.relative_to(ROOT)):file_hash(p) for folder in ('src','scripts','sim','configs')
                    for p in (ROOT / folder).rglob('*') if p.is_file() and p.suffix in ('.py','.cc','.yaml','.jinja')}
        frozen = sources()
        while True:
            if sources() != frozen:
                raise RuntimeError('Release source snapshot changed; review before restarting publication')
            try:
                rows = [json.loads(s) for s in data.read_text().splitlines() if s.strip()]
            except (FileNotFoundError, json.JSONDecodeError):
                rows = []
            if complete_membership(rows):
                break
            if not args.wait:
                raise RuntimeError('Full 240-task membership is not available')
            print('WAIT complete L2 milestone; accepted', len(rows), flush=True)
            time.sleep(30)
        env = {**os.environ, 'PHASE1_SIM': '1', 'NS3_DIR': str(ROOT / '.phase1_runtime/ns-3-dev'),
               'SIM_SOURCE': str(ROOT / 'sim/oran-kpm-scenario-v2.cc'),
               'SIM_CACHE_DIR': str(ROOT / 'data/phase1/sim_cache_corrected')}
        python = str(ROOT / '.venv/bin/python')
        def run(script, *arguments):
            return subprocess.check_output([python, str(ROOT / script), *arguments],
                                           cwd=ROOT, env=env, text=True)
        print(run('scripts/phase1_validate.py', '--level', '2', '--data', str(data)), flush=True)
        for module, arguments in [('pyflakes', ['src/', 'tests/', 'scripts/']),
                                   ('unittest', ['discover', 'tests'])]:
            subprocess.run([python, '-m', module, *arguments], cwd=ROOT, env=env, check=True)
        cache = json.loads(run('scripts/phase1_cache_manifest.py'))
        evidence = json.loads((ROOT / cache['manifest']).read_text())
        if not evidence['l2_complete'] or not evidence['l2_evidence_recomputed'] or evidence['l2_dataset_sha256'] != digest(rows):
            raise ValueError('L2 cache evidence disagrees with the complete dataset')
        staged = git('diff', '--cached', '--name-only').strip()
        if staged:
            raise RuntimeError('Unrelated staged changes exist; preserve them and review before milestone commit')
        local_files = ['data/phase1/l2_v2.jsonl', 'data/phase1/l2_v2.jsonl.generation.json',
                       'reports/phase1/l2_dataset_validation.json', cache['manifest']]
        commit_changed(local_files, 'Freeze complete validated 240-task Phase 1 L2 dataset')
        version = 'gpu-v2'
        release = ROOT / 'handoff' / version
        if (release / 'phase1_gpu_snapshot.tar.gz').exists():
            envelope = json.loads((release / 'manifest.json').read_text())
            if envelope['manifest']['datasets']['2']['canonical_sha256'] != digest(rows):
                raise ValueError('Existing release has another dataset; refusing overwrite')
            output = dict(version=version, handoff_sha256=envelope['sha256'],
                archive_sha256=file_hash(release / 'phase1_gpu_snapshot.tar.gz'),
                bytes=(release / 'phase1_gpu_snapshot.tar.gz').stat().st_size, l2_state='READY')
        else:
            output = json.loads(run('scripts/phase1_gpu_package.py', '--version', version, '--include-l2'))
        with tempfile.TemporaryDirectory(prefix='l2-snapshot-check-') as directory:
            with tarfile.open(release / 'phase1_gpu_snapshot.tar.gz') as archive:
                archive.extractall(directory, filter='data')
            checked = json.loads(subprocess.check_output([python, str(Path(directory) / 'scripts/phase1_gpu_worker.py'), '--check'],
                                 cwd=directory, text=True))
            if checked['datasets']['2']['n'] != 240 or checked['assigned']['1']:
                raise ValueError('L2 snapshot is incomplete or assigns duplicate L1 runs')
        ready = release / 'READY.md'
        ready_body = ('# gpu-v2: L2 READY\n\nFull 240-task dataset: 60 tasks per environment, validated feasible oracle/noise evidence.\n'
            'All saved no-op/noise/candidate evidence was recomputed from the pinned simulator cache.\n'
            'Start only the seven L2 models assigned by this manifest. Continue unfinished L1 in gpu-v1; do not restart L1 in gpu-v2.\n'
            'Extract this archive into worker/gpu-v2, prepare its environment, and use --level 2. Return unscored proposals.\n'
            'All scoring remains on the pinned Mac simulator. Missing/sparse supported strata are documented in the validation report, not declared infeasible.\n\n'
            + json.dumps(output, indent=2) + '\n')
        if ready.exists() and ready.read_text() != ready_body:
            raise ValueError('Existing READY record differs; refusing overwrite')
        if not ready.exists():
            ready.write_text(ready_body)
        todo = ROOT / 'TODO_PHASE1_GPU.md'
        note = ('## Latest release: gpu-v2 L2 is READY\n\n'
            'For the seven assigned L2 models, verify `handoff/gpu-v2/SHA256SUMS`,\n'
            'extract `handoff/gpu-v2/phase1_gpu_snapshot.tar.gz` into `worker/gpu-v2`,\n'
            'prepare its environment, and follow `handoff/gpu-v2/READY.md`. Run\n'
            '`phase1_gpu_worker.py --level 2` with the model/server/offload arguments\n'
            'documented below. Use gpu-v2 only for L2. Continue any unfinished four\n'
            'L1 assignments in the immutable gpu-v1 snapshot; do not rerun them in gpu-v2.\n\n'
            'Earlier counts below are dated checkpoints; this release supersedes the\n'
            'L2 waiting condition and the 212/240 generation count, not the completed-work exclusions.\n\n')
        current = todo.read_text()
        if '## Latest release: gpu-v2 L2 is READY' not in current:
            todo.write_text(current.replace('## Ownership and start conditions\n', note + '## Ownership and start conditions\n'))
        summary = ROOT / 'reports/phase1/l2_release_validation.json'
        summary_record = dict(dataset_sha256=digest(rows), n=240,
            validator=json.loads((ROOT / 'reports/phase1/l2_dataset_validation.json').read_text()),
            cache_manifest=cache['manifest'], cache_sha256=file_hash(ROOT / cache['manifest']),
            cache_evidence_recomputed=True, snapshot_extracted_check=True, release=output,
            tests='Full unittest discovery and pyflakes passed immediately before release; snapshot uses frozen source hashes',
            limitation='Dataset release only; primary model inference and simulator scoring remain pending.')
        if summary.exists():
            old = json.loads(summary.read_text())
            if old['dataset_sha256'] != digest(rows) or old['release'] != output:
                raise ValueError('Earlier release validation binds different data or snapshot')
        else:
            summary.write_text(json.dumps(summary_record, indent=2) + '\n')
        names = ['TODO_PHASE1_GPU.md', 'reports/phase1/l2_release_validation.json',
                 'reports/phase1/l2_dataset_validation.json', 'reports/phase1/milestone_publication_policy.md',
                 *[str(p.relative_to(ROOT)) for p in sorted(release.iterdir())]]
        commit_changed(names, 'Prepare validated L2 GPU milestone without repeating L1 assignments')
        publication = publish(names, 'Release full validated Phase 1 L2 dataset and GPU task queue')
        receipt = dict(verified_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                       publication=publication, dataset_sha256=digest(rows), release=output,
                       inference_complete=False, simulation_scoring_complete=False)
        done.write_text(json.dumps(receipt, indent=2) + '\n')
        commit_changed([str(done.relative_to(ROOT))], 'Record verified full L2 dataset milestone publication')
        print(json.dumps(receipt, indent=2), flush=True)


if __name__ == '__main__':
    main()
