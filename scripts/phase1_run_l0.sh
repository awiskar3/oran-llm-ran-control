#!/bin/bash
set -euo pipefail
export LLAMA_SERVER=/opt/homebrew/bin/llama-server
export LLM_NGL=99
export LLM_THREADS=6
exec .venv/bin/python src/level0_eval.py --out-dir results/phase1/l0_v2 --models llama3.2-1b,llama3.2-1b-tele,gemma2-2b,gemma2-2b-oransight,gemma2-2b-tele,phi3.5-mini,phi3.5-mini-oransight,qwen3-4b,qwen2.5-7b,qwen2.5-7b-oransight,llama3.1-8b,llama3.1-8b-oransight
