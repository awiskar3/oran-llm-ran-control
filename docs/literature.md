# Related work and resources

These are notes for the study. Repo IDs and URLs were checked on 2026-09-30.

## Level 0: O-RAN knowledge benchmarks

**ORAN-Bench-13K** (arXiv 2407.06245, CCNC 2025, MIT license): github.com/prnshv/ORAN-Bench-13K
- 13,952 LLM-generated MCQs drawn from 116 O-RAN specs, split by difficulty:

  | Split | File | Questions |
  |---|---|---|
  | Easy | `Benchmark/fin_E.json` | 1,139 |
  | Medium | `Benchmark/fin_M.json` | 9,570 |
  | Hard | `Benchmark/fin_H.json` | 3,243 |

- The files are named `.json` but are actually **JSON Lines**. Each line is `["q", ["1. a", …], "3"]`, where the answer is a 1-based string.
- The readme calls the hard file `fin_D.json`, but the real file is `fin_H.json`.
- 3 items have invalid answers ("5" or "6").

**ORANBench** (HF dataset `prnshv/ORANBench`): the 1,500-question subset (500 per level) used by ORANSight-2.0. The answer is a 0-based index. **We use this one** so our numbers are comparable to the paper's.
- Some questions refer to "the context", a leftover from generation. These are unanswerable without that context, which puts a ceiling below 100%.

Reported ORAN-Bench-13K results (arXiv 2407.06245):

| Model | Macro accuracy |
|---|---|
| Gemini-1.5 | 0.683 |
| GPT-3.5 | 0.642 |
| Mistral-7B | 0.610 |
| ORANSight (Mistral-7B + RAG) | 0.784 |

Other knowledge benchmarks:
- **TeleQnA** (2310.15051, `netop/TeleQnA`): 10k general telecom MCQs.
- **TeleMath** (2506.10674): telecom math problems.
- **TSpec-LLM** (2406.01768): a 3GPP document corpus. RAG raises GPT-4 from 51% to 72%.
- **6G-Bench** (2602.08675): 3,722 MCQs spread over 30 decision tasks.

## O-RAN / telecom-specialized LLMs

**ORANSight-2.0** (arXiv 2503.05200):
- 18 QLoRA fine-tunes trained on **RANSTRUCT**, a RAG-generated instruction dataset of 151.5k pairs (58.6% srsRAN code, 41.4% O-RAN specs).
- **RANSTRUCT itself is not released.** Only the FAISS index `NextGLab/FAISS-v2.0` and the models are public.
- Paper ORANBench averages: Qwen-7B 0.735, Llama-8B 0.692, Phi-mini 0.681, Gemma-2-2B 0.633. GPT-4o scores 0.752.
- Fine-tuning adds 6–11 points over each base model.
- GGUF builds: `mradermacher/ORANSight_*-GGUF`.

**Tele-LLMs** (arXiv 2409.05314):
- Repos: `AliMaatouk/{TinyLlama-1.1B, Llama-3.2-1B, Gemma-2-2B, Llama-3.2-3B, LLama-3-8B}-Tele(-it)`.
- These are continually pretrained on Tele-Data.
- LLama-3-8B-Tele scores 0.573 on ORANBench.

**TelecomGPT** (2407.09424): the original has no open weights. `KU-DFI/TelecomGPT-R1` exists but is 27B.

## Level 1: interpreting RAN data (closest work)

- **TeleLogs** (2507.21974, `netop/TeleLogs`): root-cause analysis from 5G drive-test telemetry. Open reasoning LLMs struggle; SFT+RL helps a lot.
- **TelecomTS** (2510.06063, `AliMaatouk/TelecomTS`): 5G testbed KPI time series for anomaly detection, root cause and QA. Foundation models struggle with noisy KPIs.
- **Gap:** we found no benchmark in which LLMs classify simulated (ns-3/5G-LENA) E2SM-KPM reports into network states. Our Level 1 fills that gap.

## Level 2: LLM decision making / RAN control

- **Agentic-V2X** (2607.04290): a small LLM writes scheduler policies for ns-3/ns3-ai behind a validator. Across 126 runs it was compared with PF, static and heuristic xApps, using PRR, tail latency, validity rate and paired tests. This is the closest to our Level 2 methodology.
- **LLM-xApp** (NDSS workshop, par.nsf.gov/biblio/10628444): a prompted LLM does slice resource allocation on OAIC.
- **ReLLM** (2511.22933): RAG LLM reallocates PRBs on OAI. Metrics: drop ratio, latency, token cost.
- **LLM-hRIC** (2504.18062): an LLM in the non-RT RIC guides RL in the near-RT RIC.
- **In-context power control** (2408.00214): ICL matches DRL without any training.
- Also: **WirelessAgent** (2409.07964), **NetLLM** (2402.02338), **AutORAN** (2603.18604), multi-scale agentic O-RAN (2602.14117).
- **LLM + ns-3 simulation generation:** 2503.13402 (5G-LENA), GenOnet (2408.13781), SIMCODE (2507.11014).
- **Common closed-loop metrics:** KPI or SLA targets met, compared against heuristic/RL/static baselines; valid-action rate; inference cost.
