#!/usr/bin/env bash
# Run the Claude reference models (provider: claude-cli in configs/models.yaml)
# through L1 and L2 with the same evaluators as the local models. Resumable:
# every step skips what is already in results/level*/<model>.jsonl.
#
#   scripts/run_claude_cli.sh                  # all claude-*-cli models
#   MODELS=claude-haiku-4.5-cli scripts/run_claude_cli.sh
#
# Environment:
#   MODELS     comma-separated registry keys (default: every claude-*-cli key)
#   PAR        models asked at the same time (default 3)
#   WORKERS    parallel ns-3 simulations for L2 (default 6, laptop limit)
#   PHASES     steps to run (default "l1 l2answer l2sim report")
#
# Long runs (blocks sleep, restarts after a crash):
#   systemd-run --user --unit=oran-claude -p Restart=on-failure -p RestartSec=10min \
#       --working-directory=$PWD /bin/bash -c "exec systemd-inhibit \
#       --what=sleep:idle:handle-lid-switch scripts/run_claude_cli.sh \
#       >> results/logs/claude_cli.out 2>&1"
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
PAR="${PAR:-3}"
WORKERS="${WORKERS:-6}"
PHASES="${PHASES:-l1 l2answer l2sim report}"
has() { [[ " $PHASES " == *" $1 "* ]]; }
MODELS="${MODELS:-$($PY -c "
import sys; sys.path.insert(0, 'src')
from oranllm.llm import load_registry
print(','.join(k for k, m in load_registry().items() if m.get('provider') == 'claude-cli'))")}"
IFS=, read -ra KEYS <<< "$MODELS"
echo "=== $(date -Is) models: ${KEYS[*]}"

has l1 && { echo "=== $(date -Is) L1"
printf '%s\n' "${KEYS[@]}" | xargs -P "$PAR" -I{} $PY src/level1_eval.py --models {}; }

has l2answer && { echo "=== $(date -Is) L2 answers"
printf '%s\n' "${KEYS[@]}" | xargs -P "$PAR" -I{} $PY src/level2_eval.py --models {} --phase answer; }

has l2sim && { echo "=== $(date -Is) L2 simulation"
$PY src/level2_eval.py --models "$MODELS" --phase simulate --workers "$WORKERS"; }

has report && { echo "=== $(date -Is) reports"
$PY src/level1_eval.py --report > /dev/null
$PY src/level2_eval.py --report > /dev/null; }
echo "=== $(date -Is) done"
