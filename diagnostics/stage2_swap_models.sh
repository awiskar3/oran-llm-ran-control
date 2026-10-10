#!/bin/bash
# Stage 2 (laptop owner's instruction, 2026-10-10): once the local-model queue has finished, delete each local GGUF
# whose every assigned run is DONE and pushed, then download the four missing models (hash-verified), queue their
# runs and restart the queue. GGUFs of blocked/partial runs are kept for a reviewed retry. Never touches other files.
set -uo pipefail
OUTER=$(cd "$(dirname "$0")/.." && pwd)
D=$OUTER/diagnostics
W=$OUTER/worker/gpu-v4
STATE=$D/gpu_queue_state.txt
MODELS=$HOME/llm/models
BRANCH=phase1-gpu-results-adhyadesh
MISSING="llama3-8b"   # 2026-10-11: tele-llama3-8b dropped (blocked by TELE_TEMPLATE_BLOCKER.md; owner chose to save time)
log() { echo "=== $(date -Is) $*"; }

log "stage2 waiting for oran-gpu-queue to finish"
while systemctl --user is-active -q oran-gpu-queue; do sleep 60; done
tail -1 "$D/gpu_queue.out" | grep -q 'queue finished' || { log "queue did not finish cleanly; stage2 aborted"; exit 1; }

cd "$OUTER"
git fetch -q origin "$BRANCH" && [ "$(git rev-list --count "origin/$BRANCH..HEAD")" = 0 ] \
    || { log "results branch not fully pushed; stage2 aborted (nothing deleted)"; exit 1; }

# job list per GGUF file, from the queue file + registry; delete only if every job is DONE with a bundle
cd "$W" && .venv/bin/python - "$D/gpu_queue.txt" "$STATE" "$MODELS" "$OUTER/returns" <<'EOF' | tee -a "$D/model_cleanup.log"
import sys, glob
from pathlib import Path
sys.path[:0] = ['scripts', 'src']
import phase1_evaluate as ev
queue, state, models, returns = sys.argv[1:]
reg = ev.registry()
done = set(l.strip() for l in open(state))
jobs = {}
for line in open(queue):
    p = line.split()
    if not p or p[0].startswith('#'):
        continue
    if p[0] == 'v1-gemma':
        key, ok = 'gemma3-12b', 'DONE v1-gemma' in done and glob.glob(f'{returns}/gpu-v1/gemma3-12b_l1_ngl*.tar.gz')
    else:
        lvl, key = p[1], p[2]
        ok = f'DONE v4 {lvl} {key}' in done and [b for b in glob.glob(f'{returns}/gpu-v4/{key}_l{lvl}_ngl*.tar.gz')
                                                if 'PARTIAL' not in b]
    jobs.setdefault(reg[key]['file'], []).append((key, bool(ok)))
for file, js in sorted(jobs.items()):
    path = Path(models) / file
    if not path.exists():
        continue
    if all(ok for _, ok in js):
        path.unlink()
        side = Path(str(path) + '.download.json')
        if side.exists():
            side.unlink()
        print('deleted', file, 'jobs:', ' '.join(k for k, _ in js))
    else:
        print('KEPT', file, 'unfinished jobs:', ' '.join(k for k, ok in js if not ok))
EOF
df -h "$MODELS" | tail -1

ok_models=
for key in $MISSING; do
    log "download $key"
    if (cd "$W" && systemd-inhibit --what=sleep:idle --why='phase1 download' .venv/bin/python scripts/phase1_gpu_download.py \
            --models "$key" --model-dir "$MODELS") >> "$D/model_download.log" 2>&1; then
        ok_models="$ok_models $key"
    else
        log "download FAILED: $key (see model_download.log)"
        echo "| $(date +%F) | $key | L1/L2 | download/hash verification failed; see diagnostics/model_download.log |" >> "$D/BLOCKERS_gpu_v4.md"
    fi
    # the downloader copies out of the HF cache; drop the cache copy so the disk does not hold two
    repo=$(cd "$W" && .venv/bin/python -c "import sys; sys.path[:0]=['scripts','src']; import phase1_evaluate as e; print(e.registry()['$key']['repo'])")
    rm -rf "$HOME/.cache/huggingface/hub/models--${repo//\//--}"
    df -h "$MODELS" | tail -1
done

has() { [[ " $ok_models " == *" $1 "* ]]; }
{
    echo "# Stage 2 (added $(date -Is) after local GGUFs were removed and missing ones downloaded)"
    if has llama3-8b; then
        echo "v4 1 llama3-8b 18 16 14 12 10 8"
        has tele-llama3-8b && echo "v4 1 tele-llama3-8b @base:llama3-8b 16 14 12 10 8"
        echo "v4 2 llama3-8b 18 16 14 12 10 8"
        has tele-llama3-8b && echo "v4 2 tele-llama3-8b @base:llama3-8b 16 14 12 10 8"
    elif has tele-llama3-8b; then
        echo "v4 1 tele-llama3-8b 18 16 14 12 10 8"; echo "v4 2 tele-llama3-8b 18 16 14 12 10 8"
    fi
    has qwen3-8b && echo "v4 2 qwen3-8b 18 16 14 12 10 8"
    has gemma3-4b && echo "v4 2 gemma3-4b 99 28 24 20 16 12"
} >> "$D/gpu_queue.txt"

cd "$OUTER"
git add -f "$D/gpu_queue.txt" "$D/BLOCKERS_gpu_v4.md" "$D/model_cleanup.log" "$D/model_download.log" "$D/stage2_swap_models.sh" "$D"/stage2.out 2>/dev/null
git commit -q -m "Stage 2: remove finished local GGUFs, download missing models, queue their runs" \
    -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git push -q origin "$BRANCH" || log "commit/push failed"

log "restarting queue"
systemctl --user reset-failed oran-gpu-queue 2>/dev/null
systemd-run --user --unit=oran-gpu-queue --working-directory="$OUTER" /bin/bash -c \
    "exec systemd-inhibit --what=sleep:idle:handle-lid-switch --why='phase1 gpu queue' diagnostics/run_gpu_queue.sh >> diagnostics/gpu_queue.out 2>&1"
log "stage2 done"
