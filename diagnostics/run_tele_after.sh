#!/bin/bash
# Tele L2 runs under the verbosity-3 exception (worker_televerb3.py, TELE_VERBOSITY_EXCEPTION.md), after the main
# GPU queue and stage 2 have finished, so only one model uses the GPU at a time. NGL matches each base model's run.
set -uo pipefail
OUTER=$(cd "$(dirname "$0")/.." && pwd)
D=$OUTER/diagnostics
W=$OUTER/worker/gpu-v4-tele-verb3
PY=$OUTER/worker/gpu-v4/.venv/bin/python
SERVER=$HOME/phase1-llama-cpp/build/bin/llama-server
MODELS=$HOME/llm/models
LOGS=$D/gpu-v4-logs
BRANCH=phase1-gpu-results-adhyadesh
JOBS="2:llama3.2-1b-tele:99 2:gemma2-2b-tele:99"   # base runs: llama3.2-1b ngl99, gemma2-2b ngl99
log() { echo "=== $(date -Is) $*"; }

log "tele waiting for stage2 and the main queue"
while systemctl --user is-active -q oran-gpu-stage2; do sleep 60; done
while systemctl --user is-active -q oran-gpu-queue; do sleep 60; done
log "GPU free; starting Tele runs"

publish() {  # level model ngl [--partial]
    "$PY" "$D/package_return.py" gpu-v4-tele-verb3 "$@" || { log "package failed"; return; }
    cd "$OUTER"
    git add returns "$D"/*.sh "$D"/*.py "$D"/*.md 2>/dev/null
    git add -f "$LOGS" "$D/tele_queue.out" 2>/dev/null
    git commit -q -m "GPU return (Tele, verbosity-3 exception): L$1 $2 ngl$3 ${4:-}" \
        -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git push -q origin "$BRANCH" || log "commit/push failed"
}

for job in $JOBS; do
    IFS=: read -r level model ngl <<< "$job"
    n=$([ "$level" = 1 ] && echo 600 || echo 240)
    out=$W/results/phase1/gpu_worker/gpu-v4/ngl$ngl/l$level
    log "$model L$level ngl$ngl smoke"
    (cd "$W" && "$PY" "$D/worker_televerb3.py" --level "$level" --model "$model" --model-dir "$MODELS" \
        --server "$SERVER" --ngl "$ngl" --smoke) > "$LOGS/tele_smoke_l${level}_${model}_ngl${ngl}.out" 2>&1
    if ! "$PY" - "$out/smoke/$model.jsonl" <<'EOF'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
sys.exit(0 if len(rows) == 2 and not any(r.get('error') for r in rows) else 1)
EOF
    then log "$model smoke FAILED (kept)"; publish "$level" "$model" "$ngl" --partial; continue; fi
    [ -f "$out/smoke/$model.jsonl.receipt.json" ] || { log "$model smoke has no receipt (CUDA evidence?)"; publish "$level" "$model" "$ngl" --partial; continue; }
    log "$model L$level ngl$ngl full"
    (cd "$W" && "$PY" "$D/worker_televerb3.py" --level "$level" --model "$model" --model-dir "$MODELS" \
        --server "$SERVER" --ngl "$ngl") >> "$LOGS/tele_full_l${level}_${model}_ngl${ngl}.out" 2>&1
    if [ -f "$out/$model.jsonl.receipt.json" ] && [ "$(wc -l < "$out/$model.jsonl")" -eq "$n" ]; then
        log "$model DONE"; publish "$level" "$model" "$ngl"
    else
        log "$model full run FAILED ($(wc -l < "$out/$model.jsonl" 2>/dev/null || echo 0)/$n kept)"; publish "$level" "$model" "$ngl" --partial
    fi
done
log "tele finished"
