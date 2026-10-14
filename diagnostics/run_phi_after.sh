#!/bin/bash
# 2026-10-14, laptop owner's request: Phi-4-mini-instruct (not in the gpu-v4 handoff; worker_phi4mini.py) on L1 and
# L2, then Phi-4 14B (in the handoff) L1 and L2 through the normal gpu-v4 queue. One model on the GPU at a time.
set -uo pipefail
OUTER=$(cd "$(dirname "$0")/.." && pwd)
D=$OUTER/diagnostics
W=$OUTER/worker/gpu-v4-phi4mini
PY=$OUTER/worker/gpu-v4/.venv/bin/python
SERVER=$HOME/phase1-llama-cpp/build/bin/llama-server
MODELS=$HOME/llm/models
LOGS=$D/gpu-v4-logs
BRANCH=phase1-gpu-results-adhyadesh
FILE=microsoft_Phi-4-mini-instruct-Q4_K_M.gguf
URL=https://huggingface.co/bartowski/microsoft_Phi-4-mini-instruct-GGUF/resolve/7ff82c2aaa4dde30121698a973765f39be5288c0/$FILE
SHA=01999f17c39cc3074afae5e9c539bc82d45f2dd7faa3917c66cbef76fce8c0c2
NGLS="99 28 24 20 16"
export PATH=$HOME/cuda-12.9/bin:$PATH
log() { echo "=== $(date -Is) $*"; }

publish() {  # level ngl [--partial]
    "$PY" "$D/package_return.py" gpu-v4-phi4mini "$1" phi4-mini "$2" ${3:-} || { log "package failed"; return; }
    cd "$OUTER"
    git add returns "$D"/*.sh "$D"/*.py "$D"/*.md 2>/dev/null
    git add -f "$LOGS" "$D/phi_queue.out" 2>/dev/null
    git commit -q -m "GPU return (phi4-mini, collaborator addition): L$1 ngl$2 ${3:-}" \
        -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git push -q origin "$BRANCH" || log "commit/push failed"
}

smoke_ok() {
    [ -f "$1.receipt.json" ] || return 1
    "$PY" -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])]; sys.exit(0 if len(r)==2 and not any(x.get("error") for x in r) else 1)' "$1"
}

if [ "$(sha256sum "$MODELS/$FILE" 2>/dev/null | cut -d' ' -f1)" != "$SHA" ]; then
    log "download $FILE"
    curl -sSfL -o "$MODELS/$FILE.part" "$URL" || { log "download FAILED"; exit 1; }
    [ "$(sha256sum "$MODELS/$FILE.part" | cut -d' ' -f1)" = "$SHA" ] || { log "hash MISMATCH (kept .part)"; exit 1; }
    mv "$MODELS/$FILE.part" "$MODELS/$FILE"
    echo "{\"repo\": \"bartowski/microsoft_Phi-4-mini-instruct-GGUF\", \"revision\": \"7ff82c2aaa4dde30121698a973765f39be5288c0\", \"file\": \"$FILE\", \"sha256\": \"$SHA\", \"downloaded_utc\": \"$(date -u -Is)\"}" > "$MODELS/$FILE.download.json"
    log "download verified"
fi

chosen=
for level in 1 2; do
    n=$([ "$level" = 1 ] && echo 600 || echo 240)
    cands=${chosen:-$NGLS}   # L2 reuses the NGL that L1 settled on (never changed inside a run)
    chosen=
    for ngl in $cands; do
        out=$W/results/phase1/gpu_worker/gpu-v4/ngl$ngl/l$level
        if ! smoke_ok "$out/smoke/phi4-mini.jsonl"; then
            log "phi4-mini L$level ngl$ngl smoke"
            (cd "$W" && LLAMA_ARG_CACHE_RAM=0 "$PY" "$D/worker_phi4mini.py" --level "$level" --model phi4-mini \
                --model-dir "$MODELS" --server "$SERVER" --ngl "$ngl" --smoke) > "$LOGS/phi4mini_smoke_l${level}_ngl${ngl}.out" 2>&1
        fi
        if smoke_ok "$out/smoke/phi4-mini.jsonl"; then chosen=$ngl; break; fi
        log "phi4-mini L$level ngl$ngl smoke FAILED (kept)"
    done
    if [ -z "$chosen" ]; then
        log "phi4-mini L$level BLOCKED: no NGL passed the smoke"; chosen=; continue
    fi
    out=$W/results/phase1/gpu_worker/gpu-v4/ngl$chosen/l$level
    log "phi4-mini L$level ngl$chosen full"
    (cd "$W" && LLAMA_ARG_CACHE_RAM=0 "$PY" "$D/worker_phi4mini.py" --level "$level" --model phi4-mini \
        --model-dir "$MODELS" --server "$SERVER" --ngl "$chosen") >> "$LOGS/phi4mini_full_l${level}_ngl${chosen}.out" 2>&1
    if [ -f "$out/phi4-mini.jsonl.receipt.json" ] && [ "$(wc -l < "$out/phi4-mini.jsonl")" -eq "$n" ]; then
        log "phi4-mini L$level DONE"; publish "$level" "$chosen"
    else
        log "phi4-mini L$level full run FAILED ($(wc -l < "$out/phi4-mini.jsonl" 2>/dev/null || echo 0)/$n kept)"
        publish "$level" "$chosen" --partial
    fi
done
log "phi4-mini finished; handing over to the gpu-v4 queue for phi4-14b"
exec "$D/run_gpu_queue.sh" >> "$D/gpu_queue.out" 2>&1
