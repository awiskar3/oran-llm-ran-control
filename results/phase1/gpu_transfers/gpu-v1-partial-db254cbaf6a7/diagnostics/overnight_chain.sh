#!/bin/bash
# Detached overnight chain (survives the Claude session): finish pinned llama.cpp build,
# probe phi4-14b offload, then run gemma3-12b and phi4-14b L1 (smoke -> full) sequentially.
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd)
LC=~/phase1-llama-cpp
export PATH=$HOME/cuda-12.9/bin:$PATH
echo "=== $(date -Is) chain start"

if [ "$(git -C $LC rev-parse --is-shallow-repository)" = true ]; then
    # full history so --version reports the real build number and >=9-char hash like the Mac build
    git -C $LC fetch -q --unshallow origin || { echo "unshallow failed; pinning abbrev to 9"; git -C $LC config core.abbrev 9; }
fi
cmake -S $LC -B $LC/build > $D/cmake_configure3.log 2>&1
cmake --build $LC/build --target llama-server -j 6 > $D/cmake_build3.log 2>&1
$LC/build/bin/llama-server --version 2>&1 | tail -2 | tee $D/llama_server_version.txt
grep -q 7fe450e19 $D/llama_server_version.txt || { echo "version check failed"; exit 1; }

cd $D
export LLAMA_ARG_CACHE_RAM=0 LLAMA_ARG_LOG_VERBOSITY=4
../worker/gpu-v1/.venv/bin/python ngl_probe.py phi4-14b 12 11 10 8 6 2>&1 | grep -v "frozen site" | tee ngl_probe/phi4-14b.summary
PHI=$(awk '/^CHOSEN phi4-14b/{print $3}' ngl_probe/phi4-14b.summary)
[ -n "$PHI" ] || { echo "phi4 probe found no working ngl"; PHI=; }

if [ -n "$PHI" ]; then
    ./run_l1_overnight.sh gemma3-12b:16 phi4-14b:$PHI
else
    ./run_l1_overnight.sh gemma3-12b:16
fi
echo "=== $(date -Is) chain done"
