#!/usr/bin/env python3
"""Build the corrected simulator without modifying any shared worktree."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import file_hash,revision


def verify_sources(root,manifest):
    for relative,expected in manifest['source_files'].items():
        path=(root/relative).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file() or file_hash(path)!=expected:
            raise ValueError(f'Source manifest mismatch: {relative}')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',default=str(Path.home()/'projects/ns-3-dev'))
    ap.add_argument('--sdk',default='/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk')
    ap.add_argument('--build-dir',default='.phase1_runtime/ns-3-dev',help='Use a new directory for independent rebuilds')
    ap.add_argument('--manifest-out',default='reports/phase1/simulator_rebuild.json')
    ap.add_argument('--recorded-build',help='Original build manifest when rebuilding a source archive without .git directories')
    ap.add_argument('--source-manifest',default='reports/phase1/simulator_source_manifest.json')
    args=ap.parse_args()
    src=Path(args.source).resolve();dst=Path(args.build_dir).resolve()
    if not dst.is_relative_to(Path.cwd().resolve()) or dst==src:
        raise ValueError('Build directory must be inside this worktree and separate from input sources')
    if args.recorded_build:
        verify_sources(src,json.loads(Path(args.source_manifest).read_text()))
    if not dst.exists():
        shutil.copytree(src,dst,ignore=shutil.ignore_patterns('.git','build','cmake-cache','__pycache__','scratch','.lock-ns3_*'))
    scratch=dst/'scratch';scratch.mkdir(exist_ok=True)
    shutil.copyfile(src/'scratch/CMakeLists.txt',scratch/'CMakeLists.txt')
    link=scratch/'oran-kpm-scenario.cc'
    if not link.exists():
        link.symlink_to(Path('sim/oran-kpm-scenario-v2.cc').resolve())
    subprocess.run([str(dst/'ns3'),'configure','--enable-modules=nr,flow-monitor','--disable-examples','--disable-tests',
                    '--',f'-DCMAKE_OSX_SYSROOT={args.sdk}'],check=True)
    subprocess.run([str(dst/'ns3'),'build','scratch/oran-kpm-scenario','-j','4'],check=True)
    binaries=list((dst/'build/scratch').glob('*oran-kpm-scenario*'))
    if args.recorded_build:
        versions=json.loads(Path(args.recorded_build).read_text())['upstream_versions']
    else:
        versions={p:subprocess.check_output(['git','-C',str(src/p),'rev-parse','HEAD'],text=True).strip()
                  for p in ['.', 'contrib/nr']}
    result=dict(git_commit=revision(),upstream_versions=versions,
        source_sha256=file_hash('sim/oran-kpm-scenario-v2.cc'),binary_sha256=file_hash(binaries[0]),sdk=args.sdk,
        compiler=subprocess.check_output(['/usr/bin/c++','--version'],text=True),build_configuration='nr,flow-monitor; default asserts on; 4 workers',
        source_directory=str(src),build_directory=str(dst),version_origin='recorded source archive provenance' if args.recorded_build else 'source Git checkout')
    output=Path(args.manifest_out)
    if output.exists() and json.loads(output.read_text()).get('binary_sha256')!=result['binary_sha256']:
        raise ValueError('Refusing to replace a build manifest for another binary; select a new manifest path')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
