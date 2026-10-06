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


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',default=str(Path.home()/'projects/ns-3-dev'))
    ap.add_argument('--sdk',default='/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk')
    args=ap.parse_args()
    src=Path(args.source);dst=Path('.phase1_runtime/ns-3-dev')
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
    versions={p:subprocess.check_output(['git','-C',str(src/p),'rev-parse','HEAD'],text=True).strip()
              for p in ['.', 'contrib/nr']}
    Path('reports/phase1/simulator_build.json').write_text(json.dumps(dict(git_commit=revision(),upstream_versions=versions,
        source_sha256=file_hash('sim/oran-kpm-scenario-v2.cc'),binary_sha256=file_hash(binaries[0]),sdk=args.sdk,
        compiler=subprocess.check_output(['/usr/bin/c++','--version'],text=True),build_configuration='nr,flow-monitor; default asserts on; 4 workers'),indent=2))


if __name__=='__main__':
    main()
