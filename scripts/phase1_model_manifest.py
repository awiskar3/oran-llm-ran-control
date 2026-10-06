#!/usr/bin/env python3
"""Model-artifact and native-template evidence; download no weights."""
import json
import sys
import os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.gguf_meta import read
from oranllm.provenance import file_hash
from phase1_evaluate import registry


def main():
    downloads=[]
    for path in Path('data/phase1/models').glob('downloads*.json'):
        downloads+=json.loads(path.read_text())
    rows=[];artifacts={}
    for key,spec in registry().items():
        path=Path(spec.get('path','missing'))
        if not path.exists():
            rows.append(dict(model=key,status='artifact not yet available',configuration=spec));continue
        canonical=str(path.resolve())
        if canonical not in artifacts:
            artifacts[canonical]=(read(path),file_hash(path))
        metadata,artifact_hash=artifacts[canonical]
        source=[r for r in downloads if r['file']==path.name]
        file_type=metadata['metadata'].get('general.file_type')
        rows.append(dict(model=key,status='available',configuration=spec,artifact_sha256=artifact_hash,
                         quantization='Q4_K_M' if file_type==15 else None,gguf_file_type=file_type,
                         gguf=metadata,download_records=source,
                         effective_template_override=dict(path=spec['chat_template_file'],sha256=file_hash(spec['chat_template_file']),
                             reason='Upstream documented instruction/newline interface; missing GGUF native template') if spec.get('chat_template_file') else None,
                         upstream_revision=source[0]['revision'] if source else None,
                         lineage_caveat='General instruct baseline is not necessarily the exact pretraining parent; paired effects compare published artifacts and cannot isolate training-recipe components.'))
        print('Recorded',key,flush=True)
    # A failed parse/hash leaves the earlier complete evidence intact.
    destination=Path('reports/phase1/model_manifest.json')
    temporary=Path(str(destination)+f'.{os.getpid()}.tmp')
    temporary.write_text(json.dumps(rows,indent=2)+'\n');temporary.replace(destination)


if __name__=='__main__':
    main()
