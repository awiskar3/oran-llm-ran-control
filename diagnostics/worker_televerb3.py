"""Run the frozen gpu-v4 worker for the three Tele keys with one documented change: llama-server log verbosity 3.

Why: the gpu-v4 worker forces LLAMA_ARG_LOG_VERBOSITY=4. At that level llama.cpp 7fe450e19 test-renders the chat
template with probe conversations at startup; the frozen Tele template (configs/phase1_instruction_newline.jinja)
raises on anything but one user message, so llama-server exits before inference (TELE_TEMPLATE_BLOCKER.md).
At verbosity 3 the server starts; real prompts are always one user message, so rendering is unchanged.

CUDA evidence: at verbosity 3 llama.cpp does not print the 'offloaded N/M layers' / 'CUDA0 model buffer' lines
(libllama INFO maps to verbosity 4), so the log-line check cannot pass. GPU use is instead proven by sampling
nvidia-smi every 2 s for the llama-server process's VRAM; each server launch of this model must have a positive
sample whose full command line (same port, model path, -ngl) equals its runtime.json command. Samples are kept in
<model>.jsonl.gpu_samples.jsonl and hashed into the receipt (evidence_rule nvidia-smi-process-vram-v1).

Approved by the laptop owner on 2026-10-11; on 2026-10-13 the repository owner delegated the GPU-evidence rule
to the laptop owner (any reliable proof of GPU use is acceptable, log lines not required). Every frozen file is untouched
(the worker's own manifest check still runs). Only configure_server_environment(), bind_hardware() and
cuda_evidence() are replaced. After the run, the receipt's log_verbosity is corrected to 3 and the exception
recorded, and a <model>.jsonl.televerb3_note.json is written. Runs live in the separate snapshot
worker/gpu-v4-tele-verb3.
Usage: same arguments as phase1_gpu_worker.py; only Tele keys are accepted.
"""
import json, os, runpy, subprocess, sys, threading, time
from pathlib import Path

WORKER = Path(__file__).resolve().parents[1] / 'worker/gpu-v4-tele-verb3/scripts/phase1_gpu_worker.py'
TELE = {'llama3.2-1b-tele', 'gemma2-2b-tele', 'tele-llama3-8b'}
RULE = 'televerb3-smi-v1'
EVIDENCE_RULE = 'nvidia-smi-process-vram-v1'
NOTE = ('LLAMA_ARG_LOG_VERBOSITY=3 instead of the gpu-v4 worker default 4, via diagnostics/worker_televerb3.py: at 4, '
        'llama.cpp 7fe450e19 probe-renders the chat template at startup and the frozen Tele template raises, so the '
        'server cannot start. Frozen files unmodified; prompts, template, decoding, parser, NGL, threads and context '
        'unchanged. At verbosity 3 the CUDA offload log lines are not printed, so GPU use is proven by nvidia-smi '
        'process-VRAM samples (every 2 s) matched to each launch by its full command line '
        '(evidence_rule nvidia-smi-process-vram-v1). Approved by the laptop owner 2026-10-11; the repository owner delegated the evidence rule to the laptop owner '
        'on 2026-10-13 (any reliable GPU proof is acceptable).')

sys.path.insert(0, str(WORKER.parent))
sys.argv[0] = str(WORKER)
args = sys.argv[1:]
model = args[args.index('--model') + 1] if '--model' in args else None
if model not in TELE:
    sys.exit('worker_televerb3.py is only for the Tele keys: ' + ', '.join(sorted(TELE)))
level = args[args.index('--level') + 1]
ngl = args[args.index('--ngl') + 1]
out = WORKER.parents[1] / 'results/phase1/gpu_worker/gpu-v4' / f'ngl{ngl}' / f'l{level}'
if '--smoke' in args:
    out = out / 'smoke'
SAMPLES = out / f'{model}.jsonl.gpu_samples.jsonl'
stop = threading.Event()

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


def sample_gpu():
    """Every 2 s, append the VRAM and full command line of each running llama-server process."""
    while not stop.wait(2):
        try:
            rows = subprocess.run(['nvidia-smi', '--query-compute-apps=pid,used_memory,gpu_uuid',
                                   '--format=csv,noheader,nounits'], capture_output=True, text=True,
                                  timeout=10).stdout
        except Exception:
            continue
        for line in rows.splitlines():
            parts = [x.strip() for x in line.split(',')]
            if len(parts) < 3 or not parts[0].isdigit():
                continue
            try:
                cmd = [c.decode(errors='replace')
                       for c in Path(f'/proc/{parts[0]}/cmdline').read_bytes().split(b'\0') if c]
                used = float(parts[1])
            except (OSError, ValueError):
                continue
            if not cmd or not cmd[0].endswith('llama-server'):
                continue
            SAMPLES.parent.mkdir(parents=True, exist_ok=True)
            with open(SAMPLES, 'a') as f:
                f.write(json.dumps(dict(utc=time.time(), pid=int(parts[0]), used_mib=used,
                                        gpu_uuid=parts[2], command=cmd)) + '\n')


def cuda_evidence(out_dir, model_key, ngl_value):
    """As the frozen check (every launch of this model, matching -ngl), but the CUDA proof is a positive
    nvidia-smi VRAM sample of that exact launch instead of the verbosity-4 log lines."""
    stop.set()
    time.sleep(0.1)
    samples = [json.loads(l) for l in open(SAMPLES)] if SAMPLES.exists() else []
    evidence = []
    for runtime in sorted((out_dir / 'server_logs').glob('*/runtime.json')):
        record = json.loads(runtime.read_text())
        command = record.get('command', [])
        if record.get('model') != model_key:
            continue
        if '-ngl' not in command or command[command.index('-ngl') + 1] != str(ngl_value):
            raise ValueError('CUDA launch layer count disagrees with worker configuration')
        mine = [x for x in samples if x['command'][1:] == command[1:] and x['used_mib'] > 0]
        if not mine:
            raise ValueError(f'No positive nvidia-smi VRAM sample for launch {runtime.parent.name}')
        log = runtime.parent / f'llama-server-{model_key}.log'
        evidence.append(dict(log=str(log.relative_to(g['ROOT'])), sha256=g['file_hash'](log),
                             runtime=str(runtime.relative_to(g['ROOT'])), runtime_sha256=g['file_hash'](runtime),
                             evidence_rule=EVIDENCE_RULE, samples=len(mine),
                             max_process_vram_mib=max(x['used_mib'] for x in mine),
                             pids=sorted({x['pid'] for x in mine}), gpu_uuid=mine[0]['gpu_uuid'],
                             samples_file=str(SAMPLES.relative_to(g['ROOT'])),
                             samples_sha256=g['file_hash'](SAMPLES)))
    if not evidence:
        raise ValueError('No model-specific CUDA server logs found')
    return evidence


g['configure_server_environment'] = configure_server_environment
g['bind_hardware'] = bind_hardware
g['cuda_evidence'] = cuda_evidence
threading.Thread(target=sample_gpu, daemon=True).start()
g['main']()
stop.set()

receipt = out / f'{model}.jsonl.receipt.json'
if receipt.exists():
    body = json.loads(receipt.read_text())
    if body.get('log_verbosity') != 3:
        body['log_verbosity'] = 3
        body['cuda_evidence_rule'] = EVIDENCE_RULE
        body['serving_exception'] = dict(rule=RULE, note=NOTE)
        receipt.write_text(json.dumps(body, indent=2) + '\n')
    (out / f'{model}.jsonl.televerb3_note.json').write_text(json.dumps(dict(rule=RULE, note=NOTE), indent=2) + '\n')
