#!/usr/bin/env python3
"""Validate the frozen source archive without extracting or rebuilding it."""
import hashlib
import json
import sys
import tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import file_hash,digest


def main():
    manifest=json.loads(Path('reports/phase1/simulator_source_manifest.json').read_text())
    archive=Path(manifest['source_archive'])
    if file_hash(archive)!=manifest['archive_sha256']:
        raise ValueError('Frozen source archive hash mismatch')
    observed={}
    with tarfile.open(archive,'r:gz') as stream:
        for member in stream:
            if not member.isfile() or not member.name.startswith('ns-3-dev/'):
                raise ValueError('Unexpected source archive member')
            name=member.name[len('ns-3-dev/'):]
            if name in observed or '..' in Path(name).parts or Path(name).is_absolute():
                raise ValueError('Duplicate or unsafe archive path')
            with stream.extractfile(member) as source:
                observed[name]=hashlib.file_digest(source,'sha256').hexdigest()
    if observed!=manifest['source_files'] or digest(observed)!=manifest['source_tree_sha256']:
        raise ValueError('Archived files do not match the source manifest')
    report=dict(complete=True,n_source_files=len(observed),archive_sha256=manifest['archive_sha256'],
                source_tree_sha256=digest(observed),method='Streamed every archived file and compared its SHA256; no extraction or rebuild.')
    Path('reports/phase1/simulator_archive_validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
