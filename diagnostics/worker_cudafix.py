"""Run the frozen gpu-v1 worker with one documented change: the CUDA evidence check.

The frozen check requires the literal 'ggml_cuda' in the server log, which llama.cpp 7fe450e19 never emits on
Linux/CUDA (see BLOCKER_cuda_evidence.md). This wrapper leaves every frozen file untouched and replaces only
cuda_evidence(): it accepts a positive 'offloaded N/M layers' count plus a positive 'CUDA0 model buffer size'.
Inference, prompts, decoding and parsing are unchanged (the check runs after all answers are written).
A note next to each receipt records the substitution. Usage: same arguments as phase1_gpu_worker.py.
"""
import json, re, runpy, sys
from pathlib import Path

WORKER = Path(__file__).resolve().parents[1] / 'worker/gpu-v1/scripts/phase1_gpu_worker.py'
sys.path.insert(0, str(WORKER.parent))
sys.argv[0] = str(WORKER)
NOTE = ('cuda_evidence() replaced by diagnostics/worker_cudafix.py: frozen check needs literal "ggml_cuda", '
        'never logged by llama.cpp 7fe450e19 on Linux/CUDA; accepted instead: offloaded N/M layers > 0 and '
        'CUDA0 model buffer size > 0. Frozen files unmodified; inference unaffected.')


def cuda_evidence(out, model, ngl, *, _g):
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
        layers = re.findall(r'offloaded\s+(\d+)/\d+\s+layers', body)
        buffers = re.findall(r'CUDA0 model buffer size\s*=\s*([\d.]+) MiB', body)
        if not layers or max(map(int, layers)) <= 0 or not buffers or max(map(float, buffers)) <= 0:
            raise ValueError('This model has no positive CUDA offload evidence')
        root = _g['ROOT']
        evidence.append(dict(log=str(log.relative_to(root)), sha256=_g['file_hash'](log),
                             runtime=str(runtime.relative_to(root)), runtime_sha256=_g['file_hash'](runtime),
                             offloaded_layers=max(map(int, layers)), cuda0_model_buffer_mib=max(map(float, buffers)),
                             evidence_rule='cudafix-v1'))
    if not evidence:
        raise ValueError('No model-specific CUDA server logs found')
    out.joinpath(f'{model}.jsonl.cudafix_note.json').write_text(json.dumps(dict(note=NOTE), indent=2) + '\n')
    return evidence


# Load the frozen module's namespace without running main(), patch, then run main().
g = runpy.run_path(str(WORKER), run_name='phase1_gpu_worker_frozen')['main'].__globals__  # live, not the copy
g['cuda_evidence'] = lambda out, model, ngl: cuda_evidence(out, model, ngl, _g=g)
g['main']()
