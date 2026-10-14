"""Bundle one completed (or partial) GPU run for return: tarball + per-file SHA256 + progress note.

Usage: package_return.py RELEASE LEVEL MODEL NGL [--partial]
Bundles, relative to worker/<RELEASE>: the frozen handoff manifest, the main result files of this model
(jsonl, meta, receipt, hardware profile, cudafix note), this model's server logs/runtime.json, every smoke
attempt of this model at this level (all NGLs, failed ones included) and, for gpu-v1, the reviewed CUDA wrapper
and launch scripts. Writes returns/<RELEASE>/<model>_l<LEVEL>_ngl<NGL>.tar.gz(+.sha256, .files.sha256).
Never edits result files.
"""
import hashlib, json, sys, tarfile, datetime
from pathlib import Path

OUTER = Path(__file__).resolve().parents[1]


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def model_files(run_dir, model):
    files = [p for p in run_dir.glob(model + '.jsonl*') if p.is_file() and not p.name.endswith('.lock')]
    if (run_dir / 'input.jsonl').exists():
        files.append(run_dir / 'input.jsonl')
    for runtime in sorted((run_dir / 'server_logs').glob('*/runtime.json')):
        if json.loads(runtime.read_text()).get('model') == model:
            files += [p for p in runtime.parent.iterdir() if p.is_file()]
    return files


def main():
    release, level, model, ngl = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    partial = '--partial' in sys.argv
    root = OUTER / 'worker' / release
    base = root / 'results/phase1/gpu_worker' / release
    if not base.exists():  # e.g. worker/gpu-v4-tele-verb3 writes under the frozen version name gpu-v4
        base = root / 'results/phase1/gpu_worker' / 'gpu-v4'
    run_dir = base / f'ngl{ngl}' / f'l{level}'
    files = [root / 'data/phase1/gpu_handoff_manifest.json'] + model_files(run_dir, model)
    for smoke in sorted(base.glob(f'ngl*/l{level}/smoke')):
        files += model_files(smoke, model)
    rel = sorted({p.relative_to(root) for p in files})
    extra = []
    if release == 'gpu-v1':
        extra = [OUTER / 'diagnostics' / n for n in
                 ('worker_cudafix.py', 'run_l1_overnight.sh', 'overnight_chain.sh', 'BLOCKER_cuda_evidence.md',
                  'resume_gpu_v1_gemma.md')]
        extra = [p for p in extra if p.exists()]
    if release == 'gpu-v4-tele-verb3':
        extra = [OUTER / 'diagnostics' / n for n in
                 ('worker_televerb3.py', 'run_tele_after.sh', 'TELE_TEMPLATE_BLOCKER.md', 'TELE_VERBOSITY_EXCEPTION.md')]
        extra = [p for p in extra if p.exists()] + sorted((OUTER / 'diagnostics/tele_template_diag').glob('*.log'))
    if release == 'gpu-v4-phi4mini':
        extra = [OUTER / 'diagnostics' / n for n in ('worker_phi4mini.py', 'run_phi_after.sh', 'PHI4MINI_ADDITION.md')]
        extra = [p for p in extra if p.exists()]
    rows = sum(1 for _ in open(run_dir / f'{model}.jsonl')) if (run_dir / f'{model}.jsonl').exists() else 0
    out = OUTER / 'returns' / release
    out.mkdir(parents=True, exist_ok=True)
    stem = f'{model}_l{level}_ngl{ngl}' + ('_PARTIAL' if partial else '')
    lines = [f'{sha(root / r)}  worker/{release}/{r}' for r in rel]
    lines += [f'{sha(p)}  {p.relative_to(OUTER)}' for p in extra]
    (out / f'{stem}.files.sha256').write_text('\n'.join(lines) + '\n')
    tar_path = out / f'{stem}.tar.gz'
    with tarfile.open(tar_path, 'w:gz') as tar:
        for r in rel:
            tar.add(root / r, arcname=f'worker/{release}/{r}')
        for p in extra:
            tar.add(p, arcname=str(p.relative_to(OUTER)))
    (out / f'{stem}.tar.gz.sha256').write_text(f'{sha(tar_path)}  {tar_path.name}\n')
    receipt = run_dir / f'{model}.jsonl.receipt.json'
    status = 'PARTIAL (no receipt)' if partial or not receipt.exists() else 'complete'
    note = OUTER / 'returns' / 'RETURNS.md'
    if not note.exists():
        note.write_text('# Returned GPU runs\n\nOne line per bundle; proposals/answers only, never scored here.\n\n'
                        '| UTC | release | level | model | ngl | rows | status | bundle |\n|---|---|---|---|---|---|---|---|\n')
    with open(note, 'a') as f:
        f.write(f'| {datetime.datetime.now(datetime.timezone.utc):%Y-%m-%dT%H:%MZ} | {release} | L{level} | {model} '
                f'| {ngl} | {rows} | {status} | `{tar_path.relative_to(OUTER)}` |\n')
    print(tar_path, rows, status)


if __name__ == '__main__':
    main()
