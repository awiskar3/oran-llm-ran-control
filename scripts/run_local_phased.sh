#!/usr/bin/env bash
# Run the v1 experiments (L1 + L2) on one machine, in phases instead of the
# split GPU-host / simulator setup of scripts/l2_*.sh:
#
#   1. L1: every model answers every scenario          (GPU)
#   2. L2: every model answers every task               (GPU)
#   3. L2: re-simulate every valid proposal             (CPU)
#   4. reports (results/level1/summary.md, results/level2/summary.md)
#
# All phases resume, so the script can simply be restarted after a crash or
# suspend. Run it detached and with sleep blocked, e.g.
#
#   systemd-inhibit --what=sleep:idle:handle-lid-switch --why="O-RAN LLM eval" \
#       setsid nohup scripts/run_local_phased.sh > results/logs/local_phased.out 2>&1 &
#
# Environment:
#   LLAMA_SERVER  llama-server binary (default: the CUDA build ~/llm/llama-b11270-cuda/llama-server)
#   LLM_NGL       GPU layers (default auto: llama-server's --fit picks what fits in VRAM)
#   WORKERS       parallel simulations in phase 3 (default 6)
#   MODELS        comma-separated registry keys (default: all, smallest first)

set -euo pipefail
cd "$(dirname "$0")/.."

export LLAMA_SERVER="${LLAMA_SERVER:-$HOME/llm/llama-b11270-cuda/llama-server}"
export LLM_NGL="${LLM_NGL:-auto}"
# llama-server keeps old prompts in a host-RAM cache (default up to 8 GiB); on a
# 14 GB laptop that pushed the session into an OOM kill. Each prompt is new, so disable it.
export LLAMA_ARG_CACHE_RAM="${LLAMA_ARG_CACHE_RAM:-0}"
WORKERS="${WORKERS:-6}"
MODELS="${MODELS:-llama3.2-1b,llama3.2-1b-tele,gemma2-2b,gemma2-2b-oransight,gemma2-2b-tele,phi3.5-mini,phi3.5-mini-oransight,qwen3-4b,qwen2.5-7b,qwen2.5-7b-oransight,llama3.1-8b,llama3.1-8b-oransight}"
PY=.venv/bin/python

stamp() { echo "=== [$(date '+%F %T')] $*"; }

stamp "phase 1: L1 answers ($MODELS)"
IFS=, read -ra KEYS <<< "$MODELS"
for k in "${KEYS[@]}"; do
    $PY src/level1_eval.py --models "$k" > /dev/null || stamp "L1 $k FAILED"
    stamp "L1 $k: $(wc -l < results/level1/$k.jsonl 2>/dev/null || echo 0) answers"
done

stamp "phase 2: L2 answers"
for k in "${KEYS[@]}"; do
    $PY src/level2_eval.py --phase answer --models "$k" || stamp "L2 answer $k FAILED"
done

stamp "phase 3: L2 re-simulation ($WORKERS workers)"
for k in "${KEYS[@]}"; do
    $PY src/level2_eval.py --phase simulate --workers "$WORKERS" --models "$k" > /dev/null \
        || stamp "L2 simulate $k FAILED"
    stamp "L2 $k simulated"
done

stamp "phase 4: reports"
$PY src/level1_eval.py --report > /dev/null
$PY src/level2_eval.py --report > /dev/null
stamp "done"
