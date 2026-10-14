"""Run the frozen gpu-v4 worker for one model that is not in the gpu-v4 handoff: phi4-mini (Phi-4-mini-instruct).

Added at the laptop owner's request on 2026-10-14 (Awiskar delegated run decisions to the laptop owner on
2026-10-13). Nothing frozen is edited; the worker's manifest check still runs on the fresh snapshot
worker/gpu-v4-phi4mini. Only the in-memory handoff spec and evaluator registry gain one entry:
  key phi4-mini, family general (no fine-tune pair), bartowski/microsoft_Phi-4-mini-instruct-GGUF
  revision 7ff82c2aaa4dde30121698a973765f39be5288c0, microsoft_Phi-4-mini-instruct-Q4_K_M.gguf,
  sha256 01999f17c39cc3074afae5e9c539bc82d45f2dd7faa3917c66cbef76fce8c0c2, GGUF native chat template,
  assigned to L1 and L2.
Everything else (prompts, parser, budgets, context 8192, threads 6, seed, temperature 0, verbosity 4, CUDA log
evidence rule, GGUF hash check) is the unmodified gpu-v4 worker. The receipt's handoff_sha256 is the digest of
the extended spec; a <model>.jsonl.phi4mini_note.json records the addition.
Usage: same arguments as phase1_gpu_worker.py with --model phi4-mini.
"""
import json, runpy, sys
from pathlib import Path

WORKER = Path(__file__).resolve().parents[1] / 'worker/gpu-v4-phi4mini/scripts/phase1_gpu_worker.py'
KEY = 'phi4-mini'
REVISION = '7ff82c2aaa4dde30121698a973765f39be5288c0'
SHA256 = '01999f17c39cc3074afae5e9c539bc82d45f2dd7faa3917c66cbef76fce8c0c2'
ENTRY = dict(family='general', repo='bartowski/microsoft_Phi-4-mini-instruct-GGUF',
             file='microsoft_Phi-4-mini-instruct-Q4_K_M.gguf', key=KEY)
NOTE = ('phi4-mini is not part of the gpu-v4 handoff; added by the laptop owner on 2026-10-14 via '
        'diagnostics/worker_phi4mini.py (in-memory spec + registry entry only; frozen files unmodified). '
        f'GGUF {ENTRY["repo"]}@{REVISION} {ENTRY["file"]} sha256 {SHA256}, native chat template. '
        'Unpaired general reference (no O-RAN/telecom fine-tune). All serving and evaluation rules unchanged.')

sys.path[:0] = [str(WORKER.parent), str(WORKER.parents[1] / 'src')]
sys.argv[0] = str(WORKER)
args = sys.argv[1:]
if '--model' not in args or args[args.index('--model') + 1] != KEY:
    sys.exit('worker_phi4mini.py only runs --model ' + KEY)

g = runpy.run_path(str(WORKER), run_name='phase1_gpu_worker_frozen')['main'].__globals__
original_check = g['check_manifest']


def check_manifest(path=g['MANIFEST']):
    spec = json.loads(json.dumps(original_check(path)))
    for level in ('1', '2'):
        spec['gpu_models'][level] = spec['gpu_models'][level] + [KEY]
    spec['models'] = spec['models'] + [dict(model=KEY, status='available', configuration=ENTRY,
                                            artifact_sha256=SHA256, quantization='Q4_K_M',
                                            upstream_revision=REVISION, collaborator_addition=NOTE)]
    return spec


original_configure = g['configure_server_environment']


def configure_server_environment(server, ngl):
    # The frozen client reads LLAMA_SERVER at import time, so import (and extend the registry) only after the
    # worker has set it; run() then imports the same module object.
    original_configure(server, ngl)
    import phase1_evaluate
    original_registry = phase1_evaluate.registry
    phase1_evaluate.registry = lambda provider_config=None: {**original_registry(provider_config), KEY: dict(ENTRY)}


g['check_manifest'] = check_manifest
g['configure_server_environment'] = configure_server_environment
g['main']()

level = args[args.index('--level') + 1]
ngl = args[args.index('--ngl') + 1]
out = WORKER.parents[1] / 'results/phase1/gpu_worker/gpu-v4' / f'ngl{ngl}' / f'l{level}'
if '--smoke' in args:
    out = out / 'smoke'
if (out / f'{KEY}.jsonl.receipt.json').exists():
    (out / f'{KEY}.jsonl.phi4mini_note.json').write_text(json.dumps(dict(note=NOTE), indent=2) + '\n')
