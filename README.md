# oran-llm-ran-control

How mature are LLMs, both O-RAN-specialized and general-purpose, at O-RAN? We evaluate them at three levels:

| Level | Question | Data | Metric |
|---|---|---|---|
| **L0: Knowledge** | Does the model know O-RAN specs? | ORANBench (1,500 MCQs from ORAN-Bench-13K, arXiv 2407.06245) | accuracy per difficulty |
| **L1: Interpretation** | Given a KPM report from a 5G RAN, can it diagnose the network state? | ns-3 / 5G-LENA scenarios with a known root cause | accuracy, macro-F1, confusion matrix |
| **L2: Decision making** | Given KPMs, an intent and control knobs, can it choose knob values that make the network meet the intent? | closed loop: LLM proposes knobs, ns-3 re-simulates | validity, intent success, knob precision |

## Layout

```
configs/models.yaml         model registry: ORANSight-2.0 / Tele-LLM fine-tunes paired with their base models
sim/oran-kpm-scenario.cc    ns-3 program (derived from cttc-nr-demo) that emits per-UE E2SM-KPM-like JSON
src/oranllm/sim.py          simulator wrapper, knob definitions, result cache
src/oranllm/scenarios.py    randomised generators for the L1 root-cause classes
src/oranllm/kpm.py          KPM summaries, symptom checks, LLM-facing report text
src/oranllm/llm.py          llama.cpp server manager + chat client
src/oranllm/stats.py        Wilson CI, exact McNemar
src/level0_eval.py          L0: ORANBench MCQ evaluation
src/level1_generate.py      L1: builds data/level1/scenarios.jsonl (simulate, verify symptoms)
src/level1_eval.py          L1: KPM-diagnosis evaluation + decision-tree/majority baselines
scripts/setup.sh            ns-3 + 5G-LENA + scenario + llama.cpp + weights
```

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
