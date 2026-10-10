"""Run the frozen gpu-v4 worker for the three Tele keys with one documented change: llama-server log verbosity 3.

Why: the gpu-v4 worker forces LLAMA_ARG_LOG_VERBOSITY=4. At that level llama.cpp 7fe450e19 test-renders the chat
template with probe conversations at startup; the frozen Tele template (configs/phase1_instruction_newline.jinja)
raises on anything but one user message, so llama-server exits before inference (TELE_TEMPLATE_BLOCKER.md).
At verbosity 3 the server starts; real prompts are always one user message, so rendering is unchanged.

Approved by the laptop owner on 2026-10-11 pending the repository owner's review. Every frozen file is untouched
(the worker's own manifest check still runs). Only configure_server_environment() and bind_hardware() are replaced:
verbosity 3 instead of 4, recorded as log_verbosity=3 plus a `serving_exception` in the hardware profile. CUDA
evidence is still required by the unmodified check (positive 'offloaded N/M layers' and CUDA model allocation,
both info-level lines). After the run, the receipt's log_verbosity is corrected to 3 and the exception recorded,
and a <model>.jsonl.televerb3_note.json is written. Runs live in the separate snapshot worker/gpu-v4-tele-verb3.
Usage: same arguments as phase1_gpu_worker.py; only Tele keys are accepted.
"""
import json, os, runpy, sys
from pathlib import Path

WORKER = Path(__file__).resolve().parents[1] / 'worker/gpu-v4-tele-verb3/scripts/phase1_gpu_worker.py'
TELE = {'llama3.2-1b-tele', 'gemma2-2b-tele', 'tele-llama3-8b'}
RULE = 'televerb3-v1'
NOTE = ('LLAMA_ARG_LOG_VERBOSITY=3 instead of the gpu-v4 worker default 4, via diagnostics/worker_televerb3.py: at 4, '
        'llama.cpp 7fe450e19 probe-renders the chat template at startup and the frozen Tele template raises, so the '
        'server cannot start. Frozen files unmodified; prompts, template, decoding, parser, NGL, threads and context '
        'unchanged; CUDA evidence still required. Approved by the laptop owner 2026-10-11, pending owner review.')

sys.path.insert(0, str(WORKER.parent))
sys.argv[0] = str(WORKER)
args = sys.argv[1:]
model = args[args.index('--model') + 1] if '--model' in args else None
if model not in TELE:
    sys.exit('worker_televerb3.py is only for the Tele keys: ' + ', '.join(sorted(TELE)))

g = runpy.run_path(str(WORKER), run_name='phase1_gpu_worker_frozen')['main'].__globals__
original_configure = g['configure_server_environment']


def configure_server_environment(server, ngl):
    original_configure(server, ngl)
    os.environ['LLAMA_ARG_LOG_VERBOSITY'] = '3'


def bind_hardware(path, context, server, ngl, spec):
    profile = Path(str(path) + '.hardware.json')
    identity = dict(hardware=context, server_sha256=g['file_hash'](server), ngl=ngl, threads=6, log_verbosity=3,
                    handoff_sha256=g['digest'](spec), serving_exception=dict(rule=RULE, note=NOTE))
    if spec.get('serving_overrides'):
        identity['serving_overrides'] = spec['serving_overrides']
    if profile.exists():
        if json.loads(profile.read_text()) != identity:
            raise ValueError('Worker hardware/runtime changed; use a new reviewed experiment')
    else:
        if path.exists() and path.stat().st_size:
            raise ValueError('Existing CUDA answers lack a hardware-bound resume profile')
        profile.write_text(json.dumps(identity, indent=2) + '\n')
    return g['file_hash'](profile)


g['configure_server_environment'] = configure_server_environment
g['bind_hardware'] = bind_hardware
g['main']()

level = args[args.index('--level') + 1]
ngl = args[args.index('--ngl') + 1]
out = WORKER.parents[1] / 'results/phase1/gpu_worker/gpu-v4' / f'ngl{ngl}' / f'l{level}'
if '--smoke' in args:
    out = out / 'smoke'
receipt = out / f'{model}.jsonl.receipt.json'
if receipt.exists():
    body = json.loads(receipt.read_text())
    if body.get('log_verbosity') != 3:
        body['log_verbosity'] = 3
        body['serving_exception'] = dict(rule=RULE, note=NOTE)
        receipt.write_text(json.dumps(body, indent=2) + '\n')
    (out / f'{model}.jsonl.televerb3_note.json').write_text(json.dumps(dict(rule=RULE, note=NOTE), indent=2) + '\n')
