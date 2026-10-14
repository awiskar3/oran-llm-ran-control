#!/usr/bin/env python3
"""Validate and score the supplemental Phase 1 Claude Code CLI returns.

The CLI returns are preserved in a separate, versioned result namespace because
their sampling settings and output-token caps differ from the primary local runs.
L2 proposals are scored only with this repository's pinned ns-3 simulator.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Set these before importing level2_eval/oranllm.sim: both modules bind their
# simulator executable and cache namespace at import time.
os.environ.update(PHASE1_SIM='1', NS3_DIR=str(ROOT / '.phase1_runtime/ns-3-dev'),
                  SIM_SOURCE=str(ROOT / 'sim/oran-kpm-scenario-v2.cc'),
                  SIM_CACHE_DIR=str(ROOT / 'data/phase1/sim_cache_corrected'))
sys.path.insert(0, str(ROOT / 'src'))
from oranllm.provenance import digest, file_hash, experiment_lock  # noqa: E402
from level1_eval import parse_reply  # noqa: E402
from level2_eval import parse_answer as parse_l2  # noqa: E402
from oranllm.stress import parse_multiple  # noqa: E402

MODELS = {
    'claude-sonnet-5.5-cli': 'claude-sonnet-5-5',
    'claude-opus-4.6-cli': 'claude-opus-4-6',
}
PARSER_SOURCES = {
    'src/level1_eval.py': '5bdf94c1f872d78d69c1d2e27587042ab537d0b4f433d10b07bbc5c137b371c4',
    'src/level2_eval.py': '9285ba0b1c2b7b189c2c8af130464c67d1b2f5926414ae42f4997792d88db4f4',
    'src/oranllm/stress.py': 'ae6847e0632b9a99eb1abe96f9218d0441474d5d84752ae1b56cdbfa03f63d6b',
    'src/oranllm/kpm.py': '49f50fe9ff6ac1e831d77df52250e0e0ea5b9160f84ae3ab6d7767fdb9667c0f',
}
PROMPT_SOURCE = 'scripts/phase1_evaluate.py'
PROMPT_SOURCE_SHA256 = '4b6c614379f3ad825e629c06d983b89f8feea3d643b8b1b1488c78019aae065e'


def cli_sha(value):
    """Hash values using the exact JSON encoding used by the source runner."""
    payload = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True).encode()
    return hashlib.sha256(payload).hexdigest()


def load_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def prompt_function(source_root):
    """Load the prompt builder from the immutable gpu-v4 snapshot tarball."""
    archive = ROOT / 'handoff/gpu-v4/phase1_gpu_snapshot.tar.gz'
    with tarfile.open(archive, 'r:gz') as bundle:
        member = bundle.extractfile(PROMPT_SOURCE)
        if member is None or hashlib.sha256(member.read()).hexdigest() != PROMPT_SOURCE_SHA256:
            raise ValueError('Frozen gpu-v4 prompt source hash mismatch')
    source_scripts = Path(source_root) / '.frozen_gpu_v4' / 'scripts'
    source_scripts.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, 'r:gz') as bundle:
        bundle.extract(PROMPT_SOURCE, path=Path(source_root) / '.frozen_gpu_v4', filter='data')
    sys.path.insert(0, str(source_scripts))
    try:
        import phase1_evaluate
    except Exception as exc:  # pragma: no cover - environment-specific diagnostic
        raise RuntimeError(f'Could not load frozen gpu-v4 prompt builder: {exc}') from exc
    if file_hash(source_scripts / 'phase1_evaluate.py') != PROMPT_SOURCE_SHA256:
        raise ValueError('Extracted prompt source changed')
    return phase1_evaluate.prompt


def source_validation(source_root, identity):
    for relative, expected in PARSER_SOURCES.items():
        if identity.get('sources', {}).get(relative) != expected or file_hash(ROOT / relative) != expected:
            raise ValueError(f'CLI parser source does not match this Phase 1 checkout: {relative}')
    if identity.get('sources', {}).get(PROMPT_SOURCE) != PROMPT_SOURCE_SHA256:
        raise ValueError('CLI prompt-builder source does not match frozen gpu-v4')
    runner = Path(source_root).parent / 'diagnostics/phase1_claude_cli_evaluate.py'
    if not runner.is_file() or identity.get('runner_sha256') != cli_sha(runner.read_bytes()):
        raise ValueError('Claude CLI runner hash does not match its recorded identity')


def validate_source(source_root, source_commit, level, model, prompt):
    expected_n = 600 if level == 1 else 240
    data_path = ROOT / f'data/phase1/l{level}_v2.jsonl'
    data_bytes = data_path.read_bytes()
    items = [json.loads(line) for line in data_bytes.splitlines()]
    if len(items) != expected_n or len({item['id'] for item in items}) != expected_n:
        raise ValueError(f'Canonical L{level} dataset has unexpected size or duplicate IDs')
    source = Path(source_root) / f'l{level}' / f'{model}.jsonl'
    source_meta_path = Path(str(source) + '.meta.json')
    rows = load_jsonl(source)
    meta = json.loads(source_meta_path.read_text())
    identity = meta
    if (identity.get('release') != 'claude-cli-v1' or identity.get('level') != level or
            identity.get('model') != model or identity.get('cli_model') != MODELS[model] or
            identity.get('n') != expected_n or identity.get('parser') != 2 or
            identity.get('dataset_sha256') != file_hash(data_path) or
            identity.get('max_tokens_enforced') is not False or
            identity.get('prompt_variant') != 0):
        raise ValueError(f'Unexpected CLI experiment identity: {source_meta_path}')
    source_validation(source_root, identity)
    expected_prompts = [prompt(item, level, 0) for item in items]
    if identity.get('prompt_sha256') != cli_sha(expected_prompts):
        raise ValueError(f'Prompt-set hash mismatch: {source}')
    if len(rows) != expected_n or {row.get('id') for row in rows} != {item['id'] for item in items}:
        raise ValueError(f'Incomplete, duplicate, or foreign answer IDs: {source}')
    if any(row.get('identity_sha256') != cli_sha(identity) for row in rows):
        raise ValueError(f'Per-answer experiment identity mismatch: {source}')
    by_id = {item['id']: item for item in items}
    for row in rows:
        item = by_id[row['id']]
        expected_prompt_hash = cli_sha(prompt(item, level, 0).encode())
        if row.get('prompt_sha256') != expected_prompt_hash or not isinstance(row.get('raw'), str):
            raise ValueError(f'Prompt or raw-answer provenance mismatch: {source}:{row["id"]}')
        if level == 1:
            if item.get('split') == 'combined':
                prediction = parse_multiple(row['raw'])
                parsed = dict(pred=prediction, labels=item['labels'], correct=prediction == sorted(item['labels']))
            else:
                prediction, method = parse_reply(row['raw'])
                parsed = dict(pred=prediction, label=item['label'], correct=prediction == item['label'])
                if row.get('parse') != method:
                    raise ValueError(f'L1 parser method mismatch: {model}:{row["id"]}')
            if any(row.get(key) != value for key, value in parsed.items()):
                raise ValueError(f'Saved L1 extraction/gold score differs from frozen parser: {model}:{row["id"]}')
        else:
            parsed = parse_l2(row['raw'], item)
            if any(row.get(key) != value for key, value in parsed.items()):
                raise ValueError(f'Saved L2 extraction differs from frozen parser: {model}:{row["id"]}')
    return source, source_meta_path, data_path, items, rows, identity


def copy_once(source, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if file_hash(source) != file_hash(destination):
            raise ValueError(f'Refusing to overwrite different artifact: {destination}')
        return
    shutil.copyfile(source, destination)


def normalized_identity(original, items, level, model, source_commit):
    identity = dict(
        dataset_sha256=digest(items),
        prompt_sha256=original['prompt_sha256'],
        model=dict(provider='anthropic', model_id=MODELS[model], route='Claude Code CLI',
                   cli_model_key=model, temperature_controlled=False, seed_controlled=False,
                   max_tokens_enforced=False, thinking='off requested'),
        parser=2, max_tokens=128 if level == 1 else 1024, context=8192,
        temperature='CLI default (uncontrolled)', seed='uncontrolled',
        source_experiment='claude-cli-v1', source_commit=source_commit,
        source_identity_sha256=cli_sha(original),
        source_prompt_sha256=original['prompt_sha256'],
    )
    return identity


def import_one(source_root, source_commit, level, model, prompt, simulate):
    source, source_meta_path, data_path, items, rows, original = validate_source(
        source_root, source_commit, level, model, prompt)
    root = ROOT / 'results/phase1/claude_cli_v1'
    original_dir = root / 'source' / f'l{level}'
    copy_once(source, original_dir / source.name)
    copy_once(source_meta_path, original_dir / source_meta_path.name)
    if level == 1:
        target_dir = root / 'l1'
    else:
        raw_target = root / 'source' / 'l2' / source.name
        target_dir = root / 'l2'
        copy_once(source, raw_target)
    target = target_dir / source.name
    target_dir.mkdir(parents=True, exist_ok=True)
    identity = normalized_identity(original, items, level, model, source_commit)
    if level == 2:
        from oranllm import sim as simulator
        identity['simulation'] = dict(binary_sha256=file_hash(simulator.binary()),
            source_sha256=file_hash(os.environ['SIM_SOURCE']),
            cache_namespace=os.environ['SIM_CACHE_DIR'])
    meta = dict(identity=identity, identity_sha256=digest(identity),
                source_git_commit=source_commit, source_path=str(source.relative_to(Path(source_root))),
                source_result_sha256=file_hash(source), source_meta_sha256=file_hash(source_meta_path),
                cli_identity=original)
    meta_path = Path(str(target) + '.meta.json')
    if meta_path.exists() and json.loads(meta_path.read_text()) != meta:
        raise ValueError(f'Existing imported identity differs: {meta_path}')
    if not target.exists():
        copy_once(source, target)
    if not meta_path.exists():
        meta_path.write_text(json.dumps(meta, indent=2) + '\n')
    source_meta_copy = Path(str(target) + '.source.json')
    source_record = dict(source_git_commit=source_commit,
                         source_path=str(source.relative_to(Path(source_root))),
                         result_sha256=file_hash(source), meta_sha256=file_hash(source_meta_path),
                         identity=original)
    if source_meta_copy.exists() and json.loads(source_meta_copy.read_text()) != source_record:
        raise ValueError(f'Existing source provenance differs: {source_meta_copy}')
    if not source_meta_copy.exists():
        source_meta_copy.write_text(json.dumps(source_record, indent=2) + '\n')

    if level == 2 and simulate:
        from phase1_evaluate import simulate_complete
        from phase1_postprocess import verify_result, verify_answers
        with experiment_lock(target):
            simulate_complete(target, items, workers=4)
        verify_result(target, items, 2)
        verify_answers(target, items, 2)
    elif level == 1:
        from phase1_postprocess import verify_result, verify_answers
        verify_result(target, items, 1)
        verify_answers(target, items, 1)

    over_budget = sum(row.get('finish_reason') == 'over_budget' for row in rows)
    valid = sum(bool(row.get('valid', row.get('pred') is not None)) for row in rows)
    return dict(model=model, level=level, n=len(rows), valid=valid,
                invalid=len(rows) - valid, over_budget=over_budget,
                source_result_sha256=file_hash(source), imported_path=str(target.relative_to(ROOT)),
                simulated=(level == 2 and simulate))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-root', type=Path, required=True,
                        help='Directory containing the fetched claude-cli-v1 folder')
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--no-simulate', action='store_true', help='Import/validate without running L2 ns-3 scoring')
    args = parser.parse_args()
    if subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, text=True).strip() != 'phase1-benchmark':
        raise RuntimeError('Only the phase1-benchmark worktree is authorized')
    source_root = args.source_root / 'claude-cli-v1'
    if not source_root.is_dir():
        source_root = args.source_root
    prompt = prompt_function(args.source_root)
    summary = []
    for level in (1, 2):
        for model in MODELS:
            summary.append(import_one(source_root, args.source_commit, level, model, prompt,
                                      simulate=not args.no_simulate))
    out = ROOT / 'reports/phase1/claude_cli_v1_import.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(source_branch='phase1-gpu-results-adhyadesh',
        source_commit=args.source_commit, imported_utc=__import__('datetime').datetime.now(
            __import__('datetime').timezone.utc).isoformat(), results=summary), indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
