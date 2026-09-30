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
src/level1_generate.py      builds data/level1/scenarios.jsonl
scripts/setup.sh            ns-3 + 5G-LENA + scenario + llama.cpp + weights
```

## Setup

```bash
scripts/setup.sh                    # builds ns-3/5G-LENA, the scenario, venv, llama.cpp, downloads GGUFs
```

`src/run_experiments.py` + `src/presets.yaml` are the original preset runner for `cttc-nr-demo`, kept for reproducibility.
Note that in `cttc-nr-demo` every UE is dropped inside a 3 m × 3 m square next to its gNB, and TX power is only applied to gNB 0.
`sim/oran-kpm-scenario.cc` fixes both.
