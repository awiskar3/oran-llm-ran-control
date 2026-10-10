#!/bin/bash
# Overnight gpu-v1 L1 queue on the GTX 1650 laptop: per model, two-case smoke -> sanity check -> full 600.
# Usage: run_l1_overnight.sh MODEL:NGL [MODEL:NGL ...]   Re-running resumes compatible partial runs.
set -euo pipefail
cd "$(dirname "$0")/../worker/gpu-v1"
export LLAMA_ARG_LOG_VERBOSITY=4   # required by TODO for gpu-v1: exposes CUDA/offload log evidence
export LLAMA_ARG_CACHE_RAM=0       # laptop RAM safety (CLAUDE.md); host prompt cache only, not decoding
SERVER=~/phase1-llama-cpp/build/bin/llama-server
for pair in "$@"; do
    model=${pair%%:*}; ngl=${pair##*:}
    echo "=== $(date -Is) $model ngl=$ngl smoke"
    .venv/bin/python ../../diagnostics/worker_cudafix.py --level 1 --model "$model" \
        --model-dir ~/llm/models --server "$SERVER" --ngl "$ngl" --smoke
    smoke=results/phase1/gpu_worker/gpu-v1/ngl$ngl/l1/smoke/$model.jsonl
    .venv/bin/python - "$smoke" <<'EOF'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
assert len(rows) == 2, rows
for r in rows:
    assert not r.get('error'), r.get('error')
    print('smoke reply:', repr((r.get('raw') or '')[:200]))
EOF
    echo "=== $(date -Is) $model ngl=$ngl full"
    .venv/bin/python ../../diagnostics/worker_cudafix.py --level 1 --model "$model" \
        --model-dir ~/llm/models --server "$SERVER" --ngl "$ngl"
    echo "=== $(date -Is) $model done"
done
