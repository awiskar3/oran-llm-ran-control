"""Provider-only identities; never describe an API as local llama.cpp hardware."""
import json
import os
import platform
from pathlib import Path
from .provenance import digest,file_hash,revision


def bind_provider(path,items,prompts,spec,parser,budget):
    if spec.get('provider') not in ('openai','anthropic','google'):
        raise ValueError('Explicit provider required')
    identity=dict(dataset_sha256=digest(items),prompt_sha256=digest(prompts),model=spec,
        artifact_sha256=None,parser=parser,max_tokens=budget,context='provider-managed',
        temperature=0 if spec.get('supports_temperature',True) else None,seed=None,
        serving=dict(kind='external-api',provider=spec['provider'],configured_model_id=spec['model_id'],
                     endpoint=spec.get('endpoint','adapter default; bound by adapter source'),
                     context_limit=None,seed_applied=False,required_repeats=3),
        sources={p:file_hash(p) for p in ('src/oranllm/providers.py','src/oranllm/provider_provenance.py',
            'scripts/phase1_evaluate.py','src/level0_eval.py','src/level1_eval.py','src/level2_eval.py',
            'src/oranllm/kpm.py','src/oranllm/stress.py')})
    if os.environ.get('PHASE1_SIM'):
        from . import sim
        identity['simulation']=dict(binary_sha256=file_hash(sim.binary()),
            source_sha256=file_hash(os.environ['SIM_SOURCE']),cache_namespace=os.environ.get('SIM_CACHE_DIR'))
    meta=Path(str(path)+'.meta.json');expected=digest(identity)
    if meta.exists():
        if json.loads(meta.read_text())['identity_sha256']!=expected:
            raise ValueError(f'incompatible provider experiment identity: {path}; use a new output directory')
    else:
        if Path(path).exists() and Path(path).stat().st_size:
            raise ValueError('unidentified legacy provider results')
        meta.parent.mkdir(parents=True,exist_ok=True)
        meta.write_text(json.dumps(dict(identity=identity,identity_sha256=expected,git_commit=revision(),
            client_host=platform.platform(),measurement_semantics='API wall-clock; not local hardware-comparable'),indent=2)+'\n')
    return expected
