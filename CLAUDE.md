# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

This is a research study on how mature LLMs are at O-RAN tasks. It compares O-RAN or telecom fine-tunes (ORANSight-2.0, Tele-LLMs) against their own base models, at three levels:

- **L0: knowledge.** ORANBench multiple-choice questions. Code: `src/level0_eval.py`.
- **L1: interpretation.** Diagnose the network state from a per-UE E2SM-KPM report produced by ns-3/5G-LENA. Code: `src/level1_generate.py` and `src/level1_eval.py`.
- **L2: decision making.** Choose control knobs so the re-simulated network meets an intent. The dataset is built by `src/level2_generate.py`, with intents in `src/oranllm/intents.py` and the knob space in `KNOBS` in `src/oranllm/sim.py`. The evaluator is `src/level2_eval.py`. Plan and decisions: `reports/level2planning/plan.md`.
  - **v2 (difficulty weighting)** is built by `src/level2_v2_build.py` into `data/level2/tasks_v2.jsonl`, the evaluator's default. It asks the same 60 questions as v1 (so v1 answers stay valid) and adds each task's weight; the evaluator never recomputes weights. `data/level2/tasks.jsonl` stays the frozen v1 set. Design: `reports/level2planning/v2_difficulty_weighting.md`.

`docs/literature.md` has related work, model repo IDs, and quirks of the benchmark files.

## Commands

The Python environment is `.venv/`. Always use `.venv/bin/python`.

```bash
scripts/setup.sh                                     # full setup: ns-3.48 + 5G-LENA (~/projects/ns-3-dev), scenario, venv, llama.cpp, GGUFs
.venv/bin/python scripts/download_models.py --only qwen2.5-7b,qwen2.5-7b-oransight

# rebuild the simulator after editing sim/oran-kpm-scenario.cc (symlinked into ns-3's scratch/)
(cd ~/projects/ns-3-dev && ./ns3 build scratch/oran-kpm-scenario)

.venv/bin/python src/level1_generate.py --per-class 40         # regenerate data/level1/scenarios.jsonl (slow: ~1 h of simulation)
.venv/bin/python src/level2_generate.py --per-env 15          # data/level2/tasks.jsonl (slow: ~18 h at 6-10 workers, resumable; done, 60 tasks)
.venv/bin/python src/level2_v2_build.py pool | select     # v2: goal pool from data/sim_cache/ (cache hits only), then the frozen weighted question set data/level2/tasks_v2.jsonl
.venv/bin/python src/level0_eval.py --models <keys> | --report
.venv/bin/python src/level1_eval.py --models <keys> [--cot] | --report | --show-prompt
.venv/bin/python src/level2_eval.py --models <keys> | --report | --show-prompt   # also --data/--out-dir for testing, --phase answer|simulate

# L2 split run: GPU host serves the models, the other machine prompts + simulates (overnight, resumable)
scripts/l2_host_models.sh                          # GPU host: download all models, serve them via a llama-server router
scripts/l2_run_eval.sh http://HOST:8080 [keys...]  # simulator machine: run L2 on every model the host offers (--list to browse)

.venv/bin/python -m pyflakes src/                              # lint (there is no test suite)
```

Model keys are the entries in `configs/models.yaml`.

Evaluation runs append results to `results/level<N>/<model>[__cot].jsonl` and resume automatically. To re-run a model from scratch, delete its file.

## Architecture

**Simulator: `sim/oran-kpm-scenario.cc`.** An ns-3 program derived from 5G-LENA's `cttc-nr-demo`, symlinked into `~/projects/ns-3-dev/scratch/`. It writes a single JSON file of per-UE KPMs: RSRP, strongest-neighbor RSRP, RSRQ, SINR, MCS, BLER, and FlowMonitor throughput, loss, delay and jitter.
- There are two slices. Every other UE is `urllc` (small packets, carrier 1) or `embb` (large packets, carrier 2).
- UE *i* is dropped around gNB `i % gNbNum`, but attaches to the gNB with the strongest received power (TX power incl. `cellPowerOffsets` minus 3GPP UMi pathloss). So power offsets move cell borders. It doesn't use 5G-LENA's `AttachToMaxRsrpGnb`, because that needs at least 20 PRBs on the URLLC carrier for the SSB.
- It fixes two bugs in `cttc-nr-demo`: the demo drops every UE inside a 3 m square next to its gNB, and it only applies TX power and numerology to gNB 0.
- The original demo is still used by `src/run_experiments.py` + `src/presets.yaml`, via `patches/5g-lena-custom-cttc-nr-demo.patch`. That is legacy, kept for reproducibility.

**Library: `src/oranllm/`.**
- **`sim.py`** runs the binary with `--key=value` params and caches results in `data/sim_cache/<sha1 of params + simulator source>.json`, so identical parameters never re-simulate, and editing `sim/oran-kpm-scenario.cc` invalidates the cache automatically. `run_many` uses threads, because each simulation is a separate process.
- **`scenarios.py`** holds the L1 class definitions (`CLASSES`; the definition text is shown to the LLM) and seeded random samplers per class. Keys starting with `_` are bookkeeping and are stripped by `sim_params()`.
- **`kpm.py`** has three jobs:
  - `summary()`: per-slice aggregates.
  - `symptoms_match()`: the filter that keeps only samples whose root cause is visible in the KPIs.
  - `to_text()`: the report table the LLM sees.

  Configuration, UE distances and packet counts are deliberately hidden from the LLM.
- **`llm.py`** spawns `llama-server` (llama.cpp, `--jinja`) per model and sends one user-turn chat request, with no system role because Gemma-2 rejects it. Decoding is greedy with a fixed seed. Environment variables:
  - `LLM_NGL`: layers to offload to the GPU.
  - `LLAMA_SERVER`: path to the binary.
  - `LLM_BASE_URL`: use an existing OpenAI-compatible server instead of spawning one. The request's model name is the registry key, which selects the model on a llama-server router; the evaluator stops early if the server doesn't list it, and retries outages for up to `LLM_RETRY_S` seconds.
  - `LLM_API_KEY`: bearer token for a remote server.
  - `LLM_THREADS`: CPU threads.
- **`stats.py`** holds the Wilson CI and the exact McNemar test. The reports pair each model with the `base:` it declares in `configs/models.yaml`.

## Invariants and gotchas

- **Keep L1 labels identifiable from KPIs alone.**
  - Every class samples 2 or 3 cells, and the generator enforces a 50/50 split per class. The `cell-count only` baseline in the L1 report must stay near chance (0.20). An earlier dataset with single-cell non-interference classes scored 0.47.
  - Any new feature that differs systematically between classes is a leak.
  - Samples that fail `symptoms_match` are rejected on purpose.
- **Minimum PRBs per carrier.** PRBs = BW / (12 · 15 kHz · 2^µ). With about 7 PRBs or fewer the cell never schedules anything, which shows up as 100% loss and `tb_count` 0. Example: numerology 4 on a 10–20 MHz carrier. Pair narrow carriers with low numerology.
- **Known L1 leak, to fix in v2: UE count.** `ueNumPergNb` ranges differ by class in `scenarios.py` (congestion/slice_imbalance 8–14, others 2–6), and the report shows the UE count, so UE count alone scores ~0.38. Fix: a shared UE range for all classes, per-cell (not per-UE) load, UE-count bins balanced in the generator, and a UE-count leakage baseline in the report.
- **The L1 dataset was generated on the collaborator's Mac** (with strongest-cell attachment). Attachment and RSRP reproduce on Linux, but dynamic KPIs (SINR, throughput, delay) differ slightly; see `reports/level2planning/cross_machine_repro.md`.
- **High mobility cannot be diagnosed** in this simulator: there are no handovers, and the channel condition model is set to never update. Don't add it as an L1 class.
- **Benchmark file format.** ORANBench (`prnshv/ORANBench`, used for L0) has 0-based answers, and its options already carry "1." to "4." prefixes. The raw ORAN-Bench-13K files are JSON Lines despite their `.json` names.
- **Long simulation runs and laptop suspend.** `sim.run` uses a 30-min wall-clock timeout, so a suspend makes in-flight simulations time out and get recorded as errors. Errors aren't cached. Restart the generator after any suspend, and block sleep during long runs with `systemd-inhibit --what=sleep:handle-lid-switch`.
- **What's committed under `data/`.** Only `data/level1/` and `data/level2/` are tracked. `data/sim_cache/`, `data/level0/` and `results/logs/` are ignored.

## Workflow preferences

- **Commits.** Make one commit per research milestone and push it to `origin main`.
- **LLM runs.** Don't launch LLM evaluation runs on the dev laptop (CPU only). The user runs them on a GPU machine.
