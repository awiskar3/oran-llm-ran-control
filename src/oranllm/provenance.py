"""Content-bound experiment identities. Never adopt unidentified legacy answers."""
import hashlib
import json
import os
import platform
import subprocess
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str,
                                    separators=(',', ':')).encode()).hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def revision():
    return subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()


def bind(path, items, prompts, spec, parser, budget, ctx, threads=None):
    """Validate/create sidecar before reading IDs or appending any answers."""
    artifact = spec.get('path')
    server = os.environ.get('LLAMA_SERVER', '/opt/homebrew/bin/llama-server')
    remote = os.environ.get('LLM_BASE_URL')
    identity = dict(dataset_sha256=digest(items), prompt_sha256=digest(prompts),
                    model={k: v for k, v in spec.items() if k != 'path'},
                    artifact_sha256=file_hash(artifact) if artifact and Path(artifact).exists() else None,
                    parser=parser, max_tokens=budget, context=ctx, temperature=0, seed=1234,
                    serving=dict(remote=remote, model_override=os.environ.get('LLM_MODEL_NAME'),
                                 server_sha256=file_hash(server) if Path(server).exists() and not remote else None,
                                 ngl=os.environ.get('LLM_NGL', '0'),
                                 threads=threads or int(os.environ.get('LLM_THREADS', '6'))),
                    sources={p: file_hash(p) for p in ['src/oranllm/llm.py', 'src/oranllm/kpm.py',
                                                      'sim/oran-kpm-scenario.cc','src/level0_eval.py',
                                                      'src/level1_eval.py','src/level2_eval.py']})
    if spec.get('chat_template_file'):
        identity['serving']['chat_template_file_sha256']=file_hash(spec['chat_template_file'])
    if os.environ.get("PHASE1_SIM"):
        from . import sim
        identity["simulation"] = dict(binary_sha256=file_hash(sim.binary()),
                                      source_sha256=file_hash(os.environ["SIM_SOURCE"]),
                                      cache_namespace=os.environ.get("SIM_CACHE_DIR"))
    meta = Path(str(path) + '.meta.json')
    expected = digest(identity)
    if meta.exists():
        old = json.loads(meta.read_text())
        if old['identity_sha256'] != expected:
            raise ValueError(f'incompatible experiment identity: {path}; use a new output directory')
    else:
        if Path(path).exists() and Path(path).stat().st_size:
            raise ValueError(f'unidentified legacy results: {path}; use a new output directory')
        meta.parent.mkdir(parents=True, exist_ok=True)
        meta.write_text(json.dumps(dict(identity=identity, identity_sha256=expected,
                                       git_commit=revision(), host=platform.platform(),
                                       machine=platform.machine()), indent=2) + '\n')
    return expected


def verify_dataset(path, items):
    meta = json.loads(Path(str(path) + '.meta.json').read_text())
    if "simulation" in meta["identity"]:
        from . import sim
        actual = dict(binary_sha256=file_hash(sim.binary()),
                      source_sha256=file_hash(os.environ["SIM_SOURCE"]),
                      cache_namespace=os.environ.get("SIM_CACHE_DIR"))
        if meta["identity"]["simulation"] != actual:
            raise ValueError(f"simulation identity mismatch: {path}")
    if meta['identity']['dataset_sha256'] != digest(items):
        raise ValueError(f'dataset mismatch: {path}')


from contextlib import contextmanager
import fcntl


@contextmanager
def experiment_lock(path):
    """Single writer per result file; refuse competing inference/simulation jobs."""
    lock=Path(str(path)+'.lock')
    lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open('a') as f:
        try:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as e:
            raise RuntimeError(f'experiment already running: {path}') from e
        try:
            yield
        finally:
            fcntl.flock(f,fcntl.LOCK_UN)
