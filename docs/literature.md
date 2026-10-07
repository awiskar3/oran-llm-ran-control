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

## Update 2026-10-07: newer and closer work

From a literature search on 2026-10-07; every arXiv ID below was opened and checked unless marked.

**Interpreting RAN telemetry (closest to L1)**
- **TeleCom-Bench** (2605.18025, KDD'26): 22.7k ZTE samples, knowledge then application (intent, entities, tool calls, RCA, solution). Text only, no simulator. RCA among large general models ranges from 26.6% (GLM-4.7) to 71.5% (Qwen3-235B).
- **QoEReasoner** (2606.01925): agentic QoE diagnosis on real RAN KPIs. It reports raw general LLMs as "not accurate nor stable" on numeric diagnosis; tools, a knowledge base and case retrieval add 18–40 points.
- **Structured-reasoning RCA** (2609.02805): evaluated on TeleLogs and TelecomTS.
- **Free-text 5G fault analysis with LLM-as-judge** (2608.21021): small frontier models reach at least 90% on fault diagnosis but stay under 60% on spec recall.
- **TN-AutoRCA** (2507.18190): alarm-based RCA for transport networks. **DAST** (2606.06261): anomaly detection on O-RAN KPIs.
- **TeleLogsAgent** (HF `netop/TeleLogsAgent`): a tool-use version of TeleLogs. Its README cites 2506.10674, which is TeleMath; the real paper ID is unverified.

**Control decisions in a loop (closest to L2)**
- **6GAgentGym / 6GAgentBench** (2603.29656): 42 tools, an environment calibrated on ns-3, L1–L3 tasks. GPT-5 succeeds on 72/51/34%; base Qwen3-VL-8B on 42/25/13%. SFT+RL brings the 8B model to GPT-5's level. The closest benchmark in spirit.
- **WirelessBench** (2603.21251): knowledge, then intent-driven allocation, then multi-step decisions. Answers are computed, not re-simulated. GPT-4o scores 68% direct and 84.6% with tools.
- **WirelessAgent++** (2603.00501), **ORION** (2603.03667, intent to O-RAN policy via MCP), **intent-based RAN management** (2507.14230, Globecom'25), **MX-AI** (2508.09197, live OAI testbed, GPT-4.1 only), **Agentic AI-RAN** (2602.24115), **NIKA** (2512.16381, IP/datacenter troubleshooting).

**Domain fine-tunes vs. general models**
- **Threat modelling with domain-adapted LMs** (2605.10808): "domain-adapted models do not consistently outperform their general-purpose counterparts."
- **GSMA Open Telco leaderboard** (HF `GSMA/leaderboard`, no paper): on TeleLogs RCA, small general models score 0.00–0.14 (Qwen2.5-7B 0.14) and frontier models 0.70–0.86 (Gemini-3-pro 0.86, GPT-5 0.78, Claude-Opus-4.6 0.70). ORANBench separates models much less (0.62–0.90). Fine-tunes that win on TeleLogs (OTel-8.3B 0.963, netLLM 0.954) were trained on that task, while NetoAI TSLAM-30B/150B (0.44/0.39) were not. Several 0.0 scores (Qwen3-32B, DeepSeek-R1) look like format or truncation failures.
- **TeleLogs paper** (2507.21974) pass@1: Qwen2.5-7B 12.1%, QwQ-32B 33.6%; SFT+RL lifts 7B to 87.0%.

**Positioning.** No benchmark found spans knowledge, KPM interpretation and simulator-verified control on one network model, and none tests public O-RAN/telecom fine-tunes against their exact base with paired statistics.
