#!/usr/bin/env python3
"""Validate and record provenance for the isolated repeat-1 ns-3 scoring copy."""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ('codex-gpt-6-astra-low', 'codex-gpt-6-luna-low')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out-dir', required=True, help='existing, separate ns-3 scoring-copy directory')
    ap.add_argument('--binary', required=True, help='exact pinned ns-3 executable')
    ap.add_argument('--source', default='sim/oran-kpm-scenario-v2.cc')
    ap.add_argument('--manifest', default='reports/phase1/simulator_build.json')
    ap.add_argument('--cache-dir', required=True)
    ap.add_argument('--workers', type=int, required=True)
    args = ap.parse_args()

    out = Path(args.out_dir).resolve()
    if not out.is_relative_to(ROOT / 'results/phase1/codex_v1'):
        raise ValueError('Scoring output must be inside the versioned Codex result tree')
    record = out / 'ns3_scoring_provenance.json'
    if record.exists():
        raise FileExistsError(f'Refusing to overwrite existing provenance: {record}')
    binary, source, manifest = map(lambda x: Path(x).resolve(), (args.binary, args.source, args.manifest))
    build = json.loads(manifest.read_text())
    binary_hash, source_hash = sha256(binary), sha256(source)
    if binary_hash != build['binary_sha256'] or source_hash != build['source_sha256']:
        raise ValueError('The supplied ns-3 binary/source do not match the pinned Phase 1 build manifest')

    audit = json.loads((ROOT / 'results/phase1/codex_v1/full/repeat1_comparison_audit.json').read_text())
    files = {}
    for model in MODELS:
        original = ROOT / 'results/phase1/codex_v1/full/repeat1/l2' / f'{model}.jsonl'
        scored = out / f'{model}.jsonl'
        original_rows, scored_rows = read_jsonl(original), read_jsonl(scored)
        expected_source_sha = next(
            run['answer_sha256'] for run in audit['runs']
            if run['repeat'] == 'repeat1' and run['level'] == 'l2' and run['model_key'] == model
        )
        if sha256(original) != expected_source_sha:
            raise ValueError(f'Original repeat-1 inference file changed: {original}')
        original_by_id = {row['id']: row for row in original_rows}
        scored_by_id = {row['id']: row for row in scored_rows}
        if len(original_rows) != 240 or len(scored_rows) != 240 or set(original_by_id) != set(scored_by_id):
            raise ValueError(f'Incomplete/foreign scored rows for {model}')
        for case_id, original_row in original_by_id.items():
            scored_row = scored_by_id[case_id]
            for key in ('id', 'raw', 'valid', 'knobs', 'identity_sha256', 'prompt_sha256'):
                if original_row.get(key) != scored_row.get(key):
                    raise ValueError(f'Inference content changed in scoring copy: {model}/{case_id}/{key}')
            if not all(key in scored_row for key in ('success', 'met', 'robust', 'gain')):
                raise ValueError(f'Missing simulation scores: {model}/{case_id}')
        files[model] = {
            'source_path': str(original.relative_to(ROOT)),
            'source_sha256': sha256(original),
            'scored_path': str(scored.relative_to(ROOT)),
            'scored_sha256': sha256(scored),
            'answers_and_proposals_preserved': True,
            'rows': len(scored_rows),
            'valid_proposals': sum(bool(row['valid']) for row in scored_rows),
            'invalid_proposals': sum(not bool(row['valid']) for row in scored_rows),
            'sim_errors': sum(bool(row.get('sim_error')) for row in scored_rows),
        }

    manifest_entry = build
    cache = Path(args.cache_dir).resolve()
    dataset_sha = next(run['dataset_sha256'] for run in audit['runs']
                       if run['repeat'] == 'repeat1' and run['level'] == 'l2')
    ns3_dir = Path(os.environ.get('NS3_DIR', binary.parents[2])).resolve()
    command = (
        f'PHASE1_SIM=1 NS3_DIR={ns3_dir} SIM_SOURCE={source} SIM_CACHE_DIR={cache} '
        f'{sys.executable} src/level2_eval.py --data data/phase1/l2_v2.jsonl --out-dir '
        f'{out.relative_to(ROOT)} --models codex-gpt-6-astra-low,codex-gpt-6-luna-low '
        f'--phase simulate --workers {args.workers}'
    )
    provenance = {
        'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'scope': 'Codex GPT repeat1 L2 only; repeat2/repeat3 excluded',
        'dataset': 'data/phase1/l2_v2.jsonl',
        'dataset_sha256': dataset_sha,
        'simulator_build_manifest': str(manifest.relative_to(ROOT)) if manifest.is_relative_to(ROOT) else str(manifest),
        'simulator_build_manifest_sha256': sha256(manifest),
        'simulator_build': manifest_entry,
        'binary_path': str(binary),
        'binary_sha256': binary_hash,
        'source_path': str(source),
        'source_sha256': source_hash,
        'scorer_sources': {
            'src/level2_eval.py': sha256(ROOT / 'src/level2_eval.py'),
            'src/oranllm/sim.py': sha256(ROOT / 'src/oranllm/sim.py'),
            'sim/oran-kpm-scenario-v2.cc': source_hash,
        },
        'execution': {
            'phase': 'simulate',
            'workers': args.workers,
            'cache_dir': str(cache),
            'cache_entries_at_recording': len(list(cache.glob('*.json'))),
            'command': command,
        },
        'model_runs': files,
        'limitations': 'L2 proposals are scored by the pinned simulator; simulator outcomes are distinct from proposal validity and model-generated claims.',
    }
    record.write_text(json.dumps(provenance, indent=2) + '\n')
    print(record.relative_to(ROOT))


if __name__ == '__main__':
    main()
