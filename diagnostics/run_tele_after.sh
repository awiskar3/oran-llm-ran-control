#!/bin/bash
# Tele runs under the verbosity-3 exception (worker_televerb3.py, TELE_VERBOSITY_EXCEPTION.md), after the main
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
# level:model:candidate NGLs (comma list; base=<key> = the NGL that base model used in the main queue)
# base runs: llama3.2-1b ngl99, gemma2-2b ngl99; llama3-8b decided by the main queue's smoke
JOBS="2:llama3.2-1b-tele:99 2:gemma2-2b-tele:99 1:tele-llama3-8b:base=llama3-8b,16,14,12,10,8 2:tele-llama3-8b:base=llama3-8b,16,14,12,10,8"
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

smoke_ok() {  # result file
    [ -f "$1.receipt.json" ] || return 1
    "$PY" -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])]; sys.exit(0 if len(r)==2 and not any(x.get("error") for x in r) else 1)' "$1"
}

gguf() {
    (cd "$W" && "$PY" -c "import sys; sys.path[:0]=['scripts','src']; import phase1_evaluate as e; print(e.registry()['$1']['file'])")
}

for job in $JOBS; do
    IFS=: read -r level model cands <<< "$job"
    n=$([ "$level" = 1 ] && echo 600 || echo 240)
    [ -f "$MODELS/$(gguf "$model")" ] || { log "$model L$level skipped: GGUF not on disk"; continue; }
    chosen=; ngl=
    for ngl in ${cands//,/ }; do
        if [[ $ngl == base=* ]]; then
            ngl=$(awk -v m="${ngl#base=}" -v l="$level" '$1=="NGL" && $2==l && $3==m {v=$4} END{print v}' "$D/gpu_queue_state.txt")
            [ -n "$ngl" ] || continue
        fi
        out=$W/results/phase1/gpu_worker/gpu-v4/ngl$ngl/l$level
        if ! smoke_ok "$out/smoke/$model.jsonl"; then
            log "$model L$level ngl$ngl smoke"
            (cd "$W" && "$PY" "$D/worker_televerb3.py" --level "$level" --model "$model" --model-dir "$MODELS" \
                --server "$SERVER" --ngl "$ngl" --smoke) > "$LOGS/tele_smoke_l${level}_${model}_ngl${ngl}.out" 2>&1
        fi
        if smoke_ok "$out/smoke/$model.jsonl"; then chosen=$ngl; break; fi
        log "$model L$level ngl$ngl smoke FAILED (kept)"
    done
    if [ -z "$chosen" ]; then
        log "$model L$level BLOCKED: no NGL passed the smoke"; publish "$level" "$model" "${ngl:-0}" --partial; continue
    fi
    out=$W/results/phase1/gpu_worker/gpu-v4/ngl$chosen/l$level
    log "$model L$level ngl$chosen full"
    (cd "$W" && "$PY" "$D/worker_televerb3.py" --level "$level" --model "$model" --model-dir "$MODELS" \
        --server "$SERVER" --ngl "$chosen") >> "$LOGS/tele_full_l${level}_${model}_ngl${chosen}.out" 2>&1
    if [ -f "$out/$model.jsonl.receipt.json" ] && [ "$(wc -l < "$out/$model.jsonl")" -eq "$n" ]; then
        log "$model L$level DONE"; publish "$level" "$model" "$chosen"
    else
        log "$model L$level full run FAILED ($(wc -l < "$out/$model.jsonl" 2>/dev/null || echo 0)/$n kept)"
        publish "$level" "$model" "$chosen" --partial
    fi
done
log "tele finished"
