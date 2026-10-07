#!/usr/bin/env bash
#
# Level 2 split run, MODEL HOST side (the machine with the GPU).
#
# Downloads every model in configs/models.yaml, then serves all of them from one
# llama-server in router mode: a client picks a model by sending its registry key
# as the "model" name, and the server swaps it in (one model in memory at a time).
# The client side is scripts/l2_run_eval.sh on the simulator machine.
#
#   scripts/l2_host_models.sh                 # download missing models, then serve
#   scripts/l2_host_models.sh --skip-download # serve what is already on disk
#
# The available models can be browsed from the other machine at
#   http://<this-host>:<port>/v1/models
#
# Environment:
#   LLAMA_SERVER  llama-server binary; use a CUDA build (default ~/llm/llama-b11270/llama-server)
#   LLM_NGL       GPU layers (default: auto if nvidia-smi works, else 0 = CPU).
#                 auto lets llama-server's --fit pick the most layers that fit
#                 in VRAM, per model (needed when 7B/8B models exceed the GPU).
#   LLM_THREADS   CPU threads (default 6)
#   PORT          listen port (default 8080)
#   L2_API_KEY    clients must send this key; defaults to the contents of
#                 .l2_api_key in the repo root (git-ignored). The client script
#                 reads the same file, so put the same key there on both machines.
#
# The server restarts itself if it crashes, and sleep is blocked while it runs.
# Stop it with Ctrl-C.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
PY="$REPO/.venv/bin/python"
LLAMA_SERVER="${LLAMA_SERVER:-$HOME/llm/llama-b11270/llama-server}"
LLAMA_SERVER="${LLAMA_SERVER/#\~/$HOME}"
PORT="${PORT:-8080}"
THREADS="${LLM_THREADS:-6}"
LOG_DIR="$REPO/results/logs"
PRESETS="$LOG_DIR/l2_presets.ini"
mkdir -p "$LOG_DIR"
if [ -z "${L2_API_KEY:-}" ] && [ -f "$REPO/.l2_api_key" ]; then
    L2_API_KEY="$(tr -d '[:space:]' < "$REPO/.l2_api_key")"
fi

[ -x "$PY" ] || { echo "missing $PY - run scripts/setup.sh first"; exit 1; }
[ -x "$LLAMA_SERVER" ] || { echo "llama-server not found at $LLAMA_SERVER (set LLAMA_SERVER)"; exit 1; }

if [ -z "${LLM_NGL:-}" ]; then
    if nvidia-smi >/dev/null 2>&1; then LLM_NGL=auto; else LLM_NGL=0; fi
fi
if [ "$LLM_NGL" = 0 ]; then
    echo "WARNING: no usable NVIDIA GPU detected, models will run on the CPU (slow)."
fi

# 1. models ---------------------------------------------------------------------
if [ "${1:-}" != "--skip-download" ]; then
    echo "=== downloading missing models (resumes; ~35 GB in total) ==="
    "$PY" scripts/download_models.py
fi

# 2. router presets: one section per downloaded model, named by its registry key -
"$PY" - "$PRESETS" "$LLM_NGL" "$THREADS" <<'EOF'
import os, sys
sys.path.insert(0, "src")
from oranllm.llm import load_registry
out, ngl, threads = sys.argv[1:]
lines = ["[*]", "ctx-size = 8192", "jinja = true", "parallel = 1",
         f"threads = {threads}"]
if ngl != "auto":  # an explicit value disables --fit's per-model choice
    lines.append(f"n-gpu-layers = {ngl}")
lines.append("")
have, missing = [], []
for key, m in load_registry().items():
    if "path" not in m:  # API models (provider: anthropic) are not served here
        continue
    if os.path.exists(m["path"]):
        lines += [f"[{key}]", f"model = {m['path']}", ""]
        have.append(key)
    else:
        missing.append(key)
open(out, "w").write("\n".join(lines))
print(f"serving {len(have)} models: {', '.join(have)}")
if missing:
    print(f"NOT on disk (skipped): {', '.join(missing)}")
EOF

# 3. serve --------------------------------------------------------------------------
echo ""
echo "=== give your friend one of these URLs ==="
for ip in $(hostname -I 2>/dev/null || true); do
    case "$ip" in *:*) continue ;; esac   # skip IPv6
    echo "    http://$ip:$PORT"
done
echo "    (browse models: <url>/v1/models; server log: $LOG_DIR/l2_host_server.log)"
if [ -n "${L2_API_KEY:-}" ]; then
    echo "    API key required: your friend needs the same key in .l2_api_key"
else
    echo "    WARNING: no API key (.l2_api_key missing); anyone who can reach the port can use it"
fi
echo ""

ARGS=(--models-preset "$PRESETS" --models-max 1 --host 0.0.0.0 --port "$PORT" --no-webui)
[ -n "${L2_API_KEY:-}" ] && ARGS+=(--api-key "$L2_API_KEY")

serve_forever() {
    while true; do
        echo "[$(date '+%F %T')] starting llama-server router on port $PORT (ngl=$LLM_NGL)"
        "$LLAMA_SERVER" "${ARGS[@]}" >>"$LOG_DIR/l2_host_server.log" 2>&1 || true
        echo "[$(date '+%F %T')] llama-server exited; restarting in 10 s (Ctrl-C to stop)"
        sleep 10
    done
}

if command -v systemd-inhibit >/dev/null 2>&1; then
    export -f serve_forever
    export LLAMA_SERVER PORT LLM_NGL LOG_DIR
    # arrays cannot be exported; pass them through a string
    export L2_ARGS="$(printf '%q ' "${ARGS[@]}")"
    exec systemd-inhibit --what=sleep:idle:handle-lid-switch --who=l2_host_models \
        --why="serving LLMs for the Level 2 run" \
        bash -c 'eval "ARGS=($L2_ARGS)"; serve_forever'
else
    serve_forever
fi
