# oran-llm-ran-control

How mature are LLMs, both O-RAN-specialized and general-purpose, at O-RAN? We evaluate them at three levels:

| Level | Question | Data | Metric |
|---|---|---|---|
| **L0: Knowledge** | Does the model know O-RAN specs? | ORANBench (1,500 MCQs from ORAN-Bench-13K, arXiv 2407.06245) | accuracy per difficulty |
| **L1: Interpretation** | Given a KPM report from a 5G RAN, can it diagnose the network state? | ns-3 / 5G-LENA scenarios with a known root cause | accuracy, macro-F1, confusion matrix |
| **L2: Decision making** | Given KPMs, an intent and control knobs, can it choose knob values that make the network meet the intent? | simulated tasks: the LLM proposes knobs once, ns-3 re-simulates (v1) | intent success, valid-answer rate, normalised gain vs. an oracle |

## Layout

```
configs/models.yaml         model registry: ORANSight-2.0 / Tele-LLM fine-tunes paired with their base models
sim/oran-kpm-scenario.cc    ns-3 program (derived from cttc-nr-demo) that emits per-UE E2SM-KPM-like JSON
src/oranllm/sim.py          simulator wrapper, knob definitions, result cache
src/oranllm/scenarios.py    randomised generators for the root-cause classes (L1 labels, L2 environments)
src/oranllm/kpm.py          KPM summaries, symptom checks, LLM-facing report text
src/oranllm/llm.py          llama.cpp server manager + chat client
src/oranllm/intents.py      L2 intents: spec, text, metric, check, normalised gain
src/oranllm/stats.py        Wilson CI, exact McNemar; weighted score, bootstrap CI, sign-flip test, Holm
src/level0_eval.py          L0: ORANBench MCQ evaluation
src/level1_generate.py      L1: builds data/level1/scenarios.jsonl (simulate, verify symptoms)
src/level1_eval.py          L1: KPM-diagnosis evaluation + decision-tree/majority baselines
src/level2_probe.py         L2 M0: simulator feasibility probe for knob control
src/level2_generate.py      L2 M1: builds data/level2/tasks.jsonl (no-op sim, oracle, intent choice)
src/level2_v2_build.py      L2 v2: goal pool (data/level2/pool.jsonl) and weighted question set (tasks_v2.jsonl)
src/level2_eval.py          L2 M2: knob-control evaluation (LLM answers, re-simulation, baselines, McNemar; v2 weighting)
reports/level2planning/     L2 plan, decisions log, M0 probe results
scripts/setup.sh            ns-3 + 5G-LENA + scenario + llama.cpp + weights
```

## Milestones

Each milestone is one commit on `main`.

### Level 1: interpretation

| Milestone | What it covers | Status |
|---|---|---|
| L1-M1: Simulator and harness | KPM scenario program, simulator wrapper with cache, llama.cpp harness | Done (`18a9d9a`) |
| L1-M2: Evaluator | Prompt, label parsing, direct and CoT modes, report with baselines and McNemar | Done (`9edef49`) |
| L1-M3: Dataset | 200 scenarios, 40 per class, kept only when the root cause is visible in the KPIs | Done (`cbcd850`) |
| L1-M4: Leak removal | Every class uses 2 or 3 cells, split 50/50; the cell-count baseline drops to 0.155 | Done (`42614b3`) |
| L1-M5: Regenerate dataset | Rebuild with strongest-cell attachment (the current data predates it) | To do |
| L1-M6: Model runs | All model pairs, direct and CoT | To do (GPU machine) |

Baselines on the current dataset: decision tree 0.985, majority class 0.200, cell count only 0.155.

### Level 2: decision making (v1)

v1 is kept simple: one answer per task, feasible single-condition intents, and the model and simulator on the same machine. Plan and decisions: `reports/level2planning/plan.md`.

| Milestone | What it covers | Status |
|---|---|---|
| L2 planning | v1 scope and decisions log | Done (`f62c9e8`) |
| L2-M0: Feasibility probe | Strongest-cell attachment; checks that knob changes leave the environment fixed, runs are deterministic, every knob moves the KPIs; timing | Done (`97ef294`) |
| L2-M1: Dataset | Intents, knob validator, generator (about 22 one-knob + 30 random oracle configs per task, plus 3 noise probes) | Done: 60 tasks, 15 per environment type |
| L2-M2: Evaluator | `src/level2_eval.py`: prompt, JSON parsing, validation, re-simulation, scoring, no-op/random/oracle baselines | Done (`aef7f35`) |
| L2-M2b: Correctness check | No-harm guard on the other slice; per-task noise band from start-time-shifted re-runs, used to filter intents and to report robust successes | Done (`6f62715`) |
| L2-M3: Model runs | All model pairs on the 60 tasks | To do (GPU machine) |
| L2-v2a: Difficulty weighting | Goal pool per network from the sim cache (`data/level2/pool.jsonl`, 173 goals); same 60 questions as v1, each with its weight w = −log₂((k+1)/(n+2)); weighted score, bootstrap CI, skill, weighted sign-flip test with Holm, sensitivity rows. Design: `reports/level2planning/v2_difficulty_weighting.md` | Done (branch `level2-v2`) |
| L2 v2+ | Feedback loop, impossible intents, multi-condition intents, energy intent, CoT, extra metrics | Later, one at a time |

Baselines on the 60 tasks (success = intent met with no harm to the other slice): no-op 0.000, random oracle candidate 0.091 (weighted 0.075), oracle best on the intent metric 0.950, oracle minimal 1.000. Details: `reports/level2planning/plan.md`.

## Setup

```bash
scripts/setup.sh                    # builds ns-3/5G-LENA, the scenario, venv, llama.cpp, downloads GGUFs
```

`src/run_experiments.py` + `src/presets.yaml` are the original preset runner for `cttc-nr-demo`, kept for reproducibility.
Note that in `cttc-nr-demo` every UE is dropped inside a 3 m × 3 m square next to its gNB, and TX power is only applied to gNB 0.
`sim/oran-kpm-scenario.cc` fixes both.

## Running the evaluations

```bash
# Level 0: 450 stratified ORANBench questions (150 per difficulty, seed 0)
.venv/bin/python src/level0_eval.py --models gemma2-2b,gemma2-2b-oransight,qwen2.5-7b,qwen2.5-7b-oransight
.venv/bin/python src/level0_eval.py --report            # -> results/level0/summary.md

# Level 1: data is in data/level1/scenarios.jsonl (regenerate with src/level1_generate.py)
.venv/bin/python src/level1_eval.py --show-prompt       # inspect the prompt
.venv/bin/python src/level1_eval.py --models qwen2.5-7b,qwen2.5-7b-oransight [--cot]
.venv/bin/python src/level1_eval.py --report            # -> results/level1/summary.md
```

```bash
# Level 2: build the dataset (slow, resumable; simulations are cached in data/sim_cache/)
.venv/bin/python src/level2_generate.py --per-env 15

# Level 2: evaluate (the LLM answers every task first, then all proposals are re-simulated in parallel)
.venv/bin/python src/level2_eval.py --show-prompt
.venv/bin/python src/level2_eval.py --models qwen2.5-7b,qwen2.5-7b-oransight
.venv/bin/python src/level2_eval.py --report           # -> results/level2/summary.md
```

Results are appended per question/sample to `results/level<N>/<model>.jsonl`, so an interrupted run resumes where it stopped.

### GPU / remote inference

By default `llama-server` runs on the CPU. For a GPU:

```bash
# CUDA build of llama.cpp + full offload
LLAMA_SERVER=~/llm/llama-cuda/llama-server LLM_NGL=99 .venv/bin/python src/level0_eval.py --models ...
# or point at an already-running OpenAI-compatible server (vLLM, Ollama, llama-server)
LLM_BASE_URL=http://gpu-box:8000/v1 LLM_MODEL_NAME=<served-name> .venv/bin/python src/level0_eval.py --models qwen2.5-7b
```

When running remotely, serve the same GGUF/HF weights listed in `configs/models.yaml`, so that the chat template and quantization match.
