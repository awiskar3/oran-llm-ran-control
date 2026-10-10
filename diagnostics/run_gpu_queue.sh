#!/bin/bash
# Sequential Phase 1 GPU queue on the GTX 1650 (one model on the device at a time).
# Job lines in QUEUE_FILE (read fresh before each job, so the queue can be edited while running):
#   v4 LEVEL MODEL NGL [NGL ...]   gpu-v4: smoke each NGL in order until one passes, then the full run at that NGL.
#                                  "@base:<model>" as first NGL = reuse the NGL chosen for that model (pair matching).
#   v1-gemma                       resume the frozen gpu-v1 gemma3-12b L1 run (NGL16, reviewed cudafix wrapper).
# Finished jobs are recorded in STATE_FILE and skipped on restart. A failed smoke keeps its directory and tries the
# next (lower) NGL; a failed full run is never retried at another NGL (blocker recorded, queue continues).
set -uo pipefail
OUTER=$(cd "$(dirname "$0")/.." && pwd)
D=$OUTER/diagnostics
QUEUE_FILE=$D/gpu_queue.txt
STATE_FILE=$D/gpu_queue_state.txt
LOGS=$D/gpu-v4-logs
SERVER=$HOME/phase1-llama-cpp/build/bin/llama-server
MODELS=$HOME/llm/models
BRANCH=phase1-gpu-results-adhyadesh
export PATH=$HOME/cuda-12.9/bin:$PATH
mkdir -p "$LOGS"; touch "$STATE_FILE"
log() { echo "=== $(date -Is) $*"; }

publish() {  # release level model ngl [--partial]
    "$OUTER/worker/gpu-v4/.venv/bin/python" "$D/package_return.py" "$@" || { log "package failed: $*"; return 1; }
    cd "$OUTER"
    git add returns "$D"/*.sh "$D"/*.py "$D"/*.md "$D"/gpu_queue*.txt 2>/dev/null
    git add -f "$LOGS" 2>/dev/null
    git commit -q -m "GPU return: $1 L$2 $3 ngl$4 ${5:-}" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" \
        && git push -q origin "$BRANCH" || log "commit/push failed (bundle kept locally)"
}

smoke_ok() {  # dir model
    local f=$1/$2.jsonl
    [ -f "$f.receipt.json" ] && "$OUTER/worker/gpu-v4/.venv/bin/python" - "$f" <<'EOF'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
sys.exit(0 if len(rows) == 2 and not any(r.get('error') for r in rows) else 1)
EOF
}

full_ok() {  # file n
    [ -f "$1.receipt.json" ] && [ "$(wc -l < "$1")" -eq "$2" ]
}

run_v4() {  # level model ngl...
    local level=$1 model=$2; shift 2
    local n=$([ "$level" = 1 ] && echo 600 || echo 240)
    local W=$OUTER/worker/gpu-v4 chosen=
    for ngl in "$@"; do
        if [[ $ngl == @base:* ]]; then
            ngl=$(awk -v m="${ngl#@base:}" -v l="$level" '$1=="NGL" && $2==l && $3==m {v=$4} END{print v}' "$STATE_FILE")
            [ -n "$ngl" ] || continue
        fi
        local sdir=$W/results/phase1/gpu_worker/gpu-v4/ngl$ngl/l$level/smoke
        if ! smoke_ok "$sdir" "$model"; then
            log "$model L$level ngl$ngl smoke"
            (cd "$W" && .venv/bin/python scripts/phase1_gpu_worker.py --level "$level" --model "$model" \
                --model-dir "$MODELS" --server "$SERVER" --ngl "$ngl" --smoke) \
                > "$LOGS/smoke_l${level}_${model}_ngl${ngl}.out" 2>&1
        fi
        if smoke_ok "$sdir" "$model"; then chosen=$ngl; break; fi
        log "$model L$level ngl$ngl smoke FAILED (kept: $sdir, $LOGS/smoke_l${level}_${model}_ngl${ngl}.out)"
        echo "SMOKEFAIL $level $model $ngl" >> "$STATE_FILE"
    done
    if [ -z "$chosen" ]; then
        log "$model L$level BLOCKED: no candidate NGL passed the smoke"
        echo "BLOCKED $level $model smoke" >> "$STATE_FILE"; return
    fi
    echo "NGL $level $model $chosen" >> "$STATE_FILE"
    log "$model L$level ngl$chosen full"
    (cd "$W" && .venv/bin/python scripts/phase1_gpu_worker.py --level "$level" --model "$model" \
        --model-dir "$MODELS" --server "$SERVER" --ngl "$chosen") \
        >> "$LOGS/full_l${level}_${model}_ngl${chosen}.out" 2>&1
    local f=$W/results/phase1/gpu_worker/gpu-v4/ngl$chosen/l$level/$model.jsonl
    if full_ok "$f" "$n"; then
        log "$model L$level ngl$chosen DONE"; echo "DONE v4 $level $model" >> "$STATE_FILE"
        publish gpu-v4 "$level" "$model" "$chosen"
    else
        log "$model L$level ngl$chosen full run FAILED ($(wc -l < "$f" 2>/dev/null || echo 0)/$n rows kept)"
        echo "BLOCKED $level $model full ngl$chosen" >> "$STATE_FILE"
        publish gpu-v4 "$level" "$model" "$chosen" --partial
    fi
}

run_v1_gemma() {
    # Exact full-run command of diagnostics/run_l1_overnight.sh (smoke already passed on 2026-10-09).
    local W=$OUTER/worker/gpu-v1
    log "gemma3-12b L1 gpu-v1 ngl16 resume"
    (cd "$W" && LLAMA_ARG_LOG_VERBOSITY=4 LLAMA_ARG_CACHE_RAM=0 .venv/bin/python ../../diagnostics/worker_cudafix.py \
        --level 1 --model gemma3-12b --model-dir "$MODELS" --server "$SERVER" --ngl 16) \
        >> "$D/gpu_v1_gemma_resume.out" 2>&1
    local f=$W/results/phase1/gpu_worker/gpu-v1/ngl16/l1/gemma3-12b.jsonl
    if full_ok "$f" 600; then
        log "gemma3-12b gpu-v1 DONE"; echo "DONE v1-gemma" >> "$STATE_FILE"; publish gpu-v1 1 gemma3-12b 16
    else
        log "gemma3-12b gpu-v1 FAILED ($(wc -l < "$f")/600 rows kept)"
        echo "BLOCKED v1-gemma" >> "$STATE_FILE"; publish gpu-v1 1 gemma3-12b 16 --partial
    fi
}

log "queue start"
while true; do
    job=$(grep -vE '^\s*(#|$)' "$QUEUE_FILE" | while read -r kind a b rest; do
        if [ "$kind" = v1-gemma ]; then
            grep -qE '^(DONE|BLOCKED) v1-gemma' "$STATE_FILE" && continue
        else
            grep -qxF "DONE v4 $a $b" "$STATE_FILE" && continue
            grep -qE "^BLOCKED $a $b " "$STATE_FILE" && continue
        fi
        echo "$kind $a $b $rest"; break
    done)
    [ -n "$job" ] || break
    set -- $job
    case $1 in
        v4) shift; run_v4 "$@" ;;
        v1-gemma) run_v1_gemma ;;
        *) log "unknown job: $job"; break ;;
    esac
done
log "queue finished"
