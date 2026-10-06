#!/bin/bash
set -euo pipefail
source scripts/phase1_sim_env.sh
exec .venv/bin/python src/level2_generate.py --phase1 --per-env 60 --max-seed 500 --n-random 30 --batch 4 --workers 4 --out data/phase1/l2_v2.jsonl
