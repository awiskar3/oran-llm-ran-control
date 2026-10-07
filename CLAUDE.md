# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

This is a research study on how mature LLMs are at O-RAN tasks. It compares O-RAN or telecom fine-tunes (ORANSight-2.0, Tele-LLMs) against their own base models, at three levels:

- **L0: knowledge.** ORANBench multiple-choice questions. Code: `src/level0_eval.py`.
- **L1: interpretation.** Diagnose the network state from a per-UE E2SM-KPM report produced by ns-3/5G-LENA. Code: `src/level1_generate.py` and `src/level1_eval.py`.
- **L2: decision making.** Choose control knobs so the re-simulated network meets an intent. The dataset is built by `src/level2_generate.py`, with intents in `src/oranllm/intents.py` and the knob space in `KNOBS` in `src/oranllm/sim.py`. The evaluator is `src/level2_eval.py`. Plan and decisions: `reports/level2planning/plan.md`.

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
.venv/bin/python src/level0_eval.py --models <keys> | --report
.venv/bin/python src/level1_eval.py --models <keys> [--cot] | --report | --show-prompt
.venv/bin/python src/level2_eval.py --models <keys> | --report | --show-prompt   # also --data/--out-dir for testing, --phase answer|simulate|rescore

# L2 split run: GPU host serves the models, the other machine prompts + simulates (overnight, resumable)
scripts/l2_host_models.sh                          # GPU host: download all models, serve them via a llama-server router
scripts/l2_run_eval.sh http://HOST:8080 [keys...]  # simulator machine: run L2 on every model the host offers (--list to browse)

# Claude reference models (claude-*-cli keys) via the Claude Code CLI on the user's login: L1, L2 answers, L2 simulation, reports
systemd-run --user --unit=oran-claude -p Restart=on-failure -p RestartSec=10min --setenv=CLAUDE_CLI=$(which claude) --working-directory=$PWD \
    /bin/bash -c "exec systemd-inhibit --what=sleep:idle:handle-lid-switch scripts/run_claude_cli.sh >> results/logs/claude_cli.out 2>&1"

# re-score stored replies after a parser change (no model calls; L2 then re-simulates changed answers)
.venv/bin/python src/level1_eval.py --rescore
.venv/bin/python src/level2_eval.py --phase rescore && .venv/bin/python src/level2_eval.py --phase simulate --models <keys>
# re-ask only the replies that hit an old, smaller token budget (--dry-run = count only)
.venv/bin/python scripts/requery_truncated.py --level 1|2 [--models <keys>] [--dry-run]
# whole local run in phases (L1, L2 answers, L2 simulation, reports); resumable
systemd-run --user --unit=oran-eval -p Restart=on-failure -p RestartSec=10min --working-directory=$PWD \
    /bin/bash -c "exec systemd-inhibit --what=sleep:idle:handle-lid-switch scripts/run_local_phased.sh >> results/logs/local_phased.out 2>&1"

.venv/bin/python -m pyflakes src/ tests/ scripts/             # lint
.venv/bin/python -m unittest discover tests                    # parser regression tests (real v1 replies)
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
- **Answer parsing (parser v2, `reports/response_analysis.md`).** L1 `parse_reply` matches whole words, skips negated mentions and returns no label when several are named (unless one is quoted). L2 `parse_answer` ignores made-up keys (`ignored_keys`), repairs or salvages a complete-but-malformed JSON object, never guesses values, and flags `copies_example`. The first `--rescore` keeps the as-run verdict (`asrun_*` / `asrun`) for the side-by-side table.
- **`llm.py`** spawns `llama-server` (llama.cpp, `--jinja`) per model and sends one user-turn chat request, with no system role because Gemma-2 rejects it. Decoding is greedy with a fixed seed. Environment variables:
  - `LLM_NGL`: layers to offload to the GPU.
  - `LLAMA_SERVER`: path to the binary.
  - `LLM_BASE_URL`: use an existing OpenAI-compatible server instead of spawning one. The request's model name is the registry key, which selects the model on a llama-server router; the evaluator stops early if the server doesn't list it, and retries outages for up to `LLM_RETRY_S` seconds.
  - `LLM_API_KEY`: bearer token for a remote server.
  - `LLM_THREADS`: CPU threads.
- **Claude models.** `open_model` picks the backend from `provider:` in `configs/models.yaml`. `claude-cli` (`ClaudeCLIModel`) runs `claude -p` from an empty directory with an empty system prompt, no tools, skills, settings or MCP, and thinking off; about 500 tokens of generic harness context remain, sampling is the default, and the token budget is only flagged (`over_budget`). `anthropic` (`AnthropicModel`, needs an API key) is the fully controlled route. Report Claude rows apart from the local models.
- **`stats.py`** holds the Wilson CI, the exact McNemar test and the Holm correction (across the fine-tune/base pairs). The reports pair each model with the `base:` it declares in `configs/models.yaml`.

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
- **What's committed under `data/`.** `data/level1/`, `data/level2/` and `data/sim_cache/` are tracked; the cache (generated on Linux) lets anyone re-score L2 answers without re-simulating known configs. `data/level0/` and `results/logs/` are ignored. Never edit `sim/oran-kpm-scenario.cc` casually: its hash is part of every cache key.

## Workflow preferences

- **Commits.** Make one commit per research milestone and push it to `origin main`.
- **LLM runs.** The user decides when models are (re-)run. The dev laptop has a GTX 1650 (4 GB); run long jobs as a systemd user unit (command above) with `LLAMA_ARG_CACHE_RAM=0`, because 7–8B models with partial offload pushed the 14 GB laptop into two systemd-oomd kills.
- **Same rule for every model.** Prompt, token budget and decoding are identical for all models; parser changes are re-applied to every stored reply and reported next to the as-run scores.
