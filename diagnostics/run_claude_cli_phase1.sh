#!/bin/bash
# Phase 1 Claude CLI answers, one question at a time (uses the laptop owner's Claude usage limit).
# Order: Sonnet 5.5 L1, L2, then Opus 4.6 L1, L2. Commit + push after each completed model/level.
set -uo pipefail
OUTER=$(cd "$(dirname "$0")/.." && pwd)
PY=$OUTER/worker/gpu-v4/.venv/bin/python
BRANCH=phase1-gpu-results-adhyadesh
log() { echo "=== $(date -Is) $*"; }
for job in claude-sonnet-5.5-cli:1 claude-sonnet-5.5-cli:2 claude-opus-4.6-cli:1 claude-opus-4.6-cli:2; do
    model=${job%:*}; level=${job#*:}
    log "$model L$level start"
    if "$PY" "$OUTER/diagnostics/phase1_claude_cli_evaluate.py" --level "$level" --model "$model"; then
        log "$model L$level DONE"
        cd "$OUTER" && git add claude-cli-v1 diagnostics/phase1_claude_cli_evaluate.py diagnostics/run_claude_cli_phase1.sh \
            && git add -f diagnostics/claude_cli.out \
            && git commit -q -m "Claude CLI Phase 1 answers: L$level $model (for Awiskar to simulate/evaluate)" \
               -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" \
            && git push -q origin "$BRANCH" || log "commit/push failed"
    else
        log "$model L$level FAILED (partial answers kept)"; exit 1
    fi
done
log "claude cli finished"
