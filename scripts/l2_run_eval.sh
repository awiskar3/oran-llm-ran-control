#!/usr/bin/env bash
#
# Level 2 split run, SIMULATOR side (the machine with ns-3).
#
# Sends the Level 2 prompts to the model host started with scripts/l2_host_models.sh,
# parses the answers and re-simulates them with the local ns-3. Meant to be left
# running overnight:
#   * the models are taken one at a time, and model k is simulated while the
#     host answers for model k+1;
#   * everything resumes, so if something breaks, just start the script again;
#   * a model that keeps failing is skipped, and the rest still run;
#   * sleep is blocked while it runs (systemd-inhibit on Linux, caffeinate on macOS).
#
#   scripts/l2_run_eval.sh http://HOST:8080            # every model the host offers
#   scripts/l2_run_eval.sh http://HOST:8080 qwen2.5-7b qwen2.5-7b-oransight
#   scripts/l2_run_eval.sh http://HOST:8080 --list     # only show the host's models
#
# Environment:
#   LLM_API_KEY   the host's API key; defaults to the contents of .l2_api_key in
#                 the repo root (git-ignored; the same file the host reads)
#   SIM_WORKERS   parallel ns-3 simulations (default: CPU count - 2)
#   NS3_DIR       ns-3 checkout (default ~/projects/ns-3-dev)
#   L2_DATA, L2_OUT_DIR  other task file / output directory, e.g. a 2-task smoke test:
#                 head -2 data/level2/tasks.jsonl > /tmp/t.jsonl
#                 L2_DATA=/tmp/t.jsonl L2_OUT_DIR=/tmp/l2 scripts/l2_run_eval.sh URL llama3.2-1b
#
# Results: results/level2/<model>.jsonl and results/level2/summary.md, plus a
# results/level2_results_<timestamp>.tgz bundle to send back.
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
PY="$REPO/.venv/bin/python"

URL="${1:-}"
[ -n "$URL" ] || { sed -n '3,25p' "$0"; exit 1; }
shift
URL="${URL%/}"; URL="${URL%/v1}"

# keep the machine awake: re-run this script under an inhibitor once
if [ -z "${L2_AWAKE:-}" ]; then
    export L2_AWAKE=1
    if command -v systemd-inhibit >/dev/null 2>&1; then
        exec systemd-inhibit --what=sleep:idle:handle-lid-switch --who=l2_run_eval \
            --why="Level 2 evaluation" "$0" "$URL" "$@"
    elif command -v caffeinate >/dev/null 2>&1; then
        exec caffeinate -dims "$0" "$URL" "$@"
    else
        echo "WARNING: cannot block sleep; keep the machine awake yourself."
    fi
fi

if [ -z "${LLM_API_KEY:-}" ] && [ -f "$REPO/.l2_api_key" ]; then
    LLM_API_KEY="$(tr -d '[:space:]' < "$REPO/.l2_api_key")"
fi
export LLM_API_KEY="${LLM_API_KEY:-}"
auth=()
[ -n "${LLM_API_KEY:-}" ] && auth=(-H "Authorization: Bearer $LLM_API_KEY")

# 1. checks ---------------------------------------------------------------------
[ -x "$PY" ] || { echo "missing $PY - run scripts/setup.sh first"; exit 1; }
[ -f data/level2/tasks_v2.jsonl ] || { echo "missing data/level2/tasks_v2.jsonl - git pull"; exit 1; }
"$PY" -c 'import sys; sys.path.insert(0, "src"); from oranllm import sim; print("ns-3 binary:", sim.binary())' \
    || exit 1

echo "waiting for the model host at $URL ..."
until curl -sf ${auth[@]+"${auth[@]}"} "$URL/v1/models" -o /dev/null; do sleep 30; done

# models the host offers that are also in configs/models.yaml, in registry order
AVAILABLE=$(curl -sf ${auth[@]+"${auth[@]}"} "$URL/v1/models" | "$PY" -c '
import json, sys
sys.path.insert(0, "src")
from oranllm.llm import load_registry
ids = {m["id"] for m in json.load(sys.stdin)["data"]}
print(" ".join(k for k in load_registry() if k in ids))')

if [ "${1:-}" = "--list" ]; then
    echo "models on $URL: $AVAILABLE"
    exit 0
fi
if [ $# -gt 0 ]; then MODELS="$*"; else MODELS="$AVAILABLE"; fi
for m in $MODELS; do
    case " $AVAILABLE " in *" $m "*) ;; *) echo "host does not offer $m (it has: $AVAILABLE)"; exit 1 ;; esac
done
[ -n "$MODELS" ] || { echo "the host offers no models from configs/models.yaml"; exit 1; }

STAMP=$(date '+%Y%m%d_%H%M%S')
RUN="$REPO/results/logs/l2_run_$STAMP"
mkdir -p "$RUN"
LOG="$RUN/run.log"
echo "models: $MODELS"
echo "log:    $LOG (per-model logs in $RUN/)"

log() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }

export LLM_BASE_URL="$URL"
export LLM_RETRY_S="${LLM_RETRY_S:-900}"   # how long one request rides out a host outage
WORKERS=()
[ -n "${SIM_WORKERS:-}" ] && WORKERS=(--workers "$SIM_WORKERS")
OUT_DIR="${L2_OUT_DIR:-$REPO/results/level2}"
EVAL=("$PY" src/level2_eval.py --data "${L2_DATA:-$REPO/data/level2/tasks_v2.jsonl}" --out-dir "$OUT_DIR")

# 2. answers (remote GPU), one model at a time, in the background ------------------
answer_all() {
    for m in $MODELS; do
        for attempt in 1 2 3; do
            log "answer   $m (attempt $attempt)"
            if "${EVAL[@]}" --phase answer --models "$m" >>"$RUN/$m.answer.log" 2>&1; then
                touch "$RUN/$m.answered"
                break
            fi
            log "answer   $m failed, see $RUN/$m.answer.log"
            # wait for the host to come back before retrying
            until curl -sf ${auth[@]+"${auth[@]}"} "$URL/v1/models" -o /dev/null; do sleep 60; done
        done
        [ -f "$RUN/$m.answered" ] || { touch "$RUN/$m.failed"; log "answer   $m SKIPPED after 3 attempts"; }
    done
}
answer_all &
ANSWER_PID=$!
trap 'kill $ANSWER_PID 2>/dev/null' EXIT

# 3. simulations (local CPU), each model as soon as its answers are in -------------
for m in $MODELS; do
    until [ -f "$RUN/$m.answered" ] || [ -f "$RUN/$m.failed" ]; do sleep 20; done
    [ -f "$RUN/$m.failed" ] && continue
    for attempt in 1 2; do
        log "simulate $m (attempt $attempt)"
        if "${EVAL[@]}" --phase simulate --models "$m" ${WORKERS[@]+"${WORKERS[@]}"} \
                >>"$RUN/$m.simulate.log" 2>&1; then
            log "done     $m"
            break
        fi
        log "simulate $m failed, see $RUN/$m.simulate.log"
    done
done
wait $ANSWER_PID

# 4. report and bundle ----------------------------------------------------------------
"${EVAL[@]}" --report >"$RUN/report.log" 2>&1 || log "report failed, see $RUN/report.log"
BUNDLE="$REPO/results/level2_results_$STAMP.tgz"
tar czf "$BUNDLE" -C "$OUT_DIR/.." "$(basename "$OUT_DIR")" -C "$REPO" "results/logs/l2_run_$STAMP"
log "finished. skipped: $(cd "$RUN" && ls *.failed 2>/dev/null | sed 's/.failed//' | tr '\n' ' ')"
log "report: $OUT_DIR/summary.md   bundle to send back: $BUNDLE"
