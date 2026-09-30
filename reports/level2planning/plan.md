# Level 2 planning: decision making (knob control)

Date: 2026-09-30. Status: planned, nothing implemented yet.

## Guiding decision

**Start simple and add complications later.** v1 is the smallest version of
Level 2 that still produces a meaningful comparison between each fine-tune
and its base model. Everything in "Deferred to later versions" below waits
until v1 works and has been run.

## Decisions log

| # | Question | Decision | Why |
|---|---|---|---|
| 1 | Include infeasible intents, where the model has to say "can't be done"? | **No, not in v1.** Every v1 task has a known solution. | Keep v1 simple. Infeasible intents add a second answer type and a second metric. |
| 2 | Single-shot or closed-loop? | **Single-shot only in v1.** The closed loop (up to 3 rounds with re-simulated KPM feedback) comes later. | Keep v1 simple. Single-shot needs no simulation inside the evaluation loop. |
| 3 | How much of the knob space, oracle and metric set goes into v1? | **Minimal set only** (see "v1 scope"). | Same principle. |
| 4 | Where the simulations run during evaluation | **The model and the simulator run on the same machine.** `level2_eval.py` starts `llama-server` itself, the way L1 does, and runs the ns-3 re-simulations locally in the same run. Nothing runs remote, there's no network split, and there's no separate scoring pass. | Simplest setup. One command produces the final scores. |

## Running Level 2 (consequences of decision 4)

- The eval machine (the GPU machine) needs the simulator built there too. `scripts/setup.sh` already installs ns-3.48, 5G-LENA and `oran-kpm-scenario`, next to llama.cpp and the GGUFs.
- The dataset (M1) is generated once, including the oracle sweep, and committed under `data/level2/`. The eval machine doesn't re-run the oracle. It only simulates each model's proposed config, which is one sim per task per model.
- `data/sim_cache/` stays local and git-ignored. When two models propose the same config, the sim is a cache hit.
- While the model generates, the sims wait. While the sims run, the GPU is idle. With single-shot tasks, the eval queries the LLM for every task first, then runs all the sims in parallel with `run_many`. This keeps it simple and makes good use of the CPU.

## Task definition (v1)

- **Input to the LLM:**
  - the L1-style per-UE KPM report (`kpm.to_text`)
  - the current knob settings. A controller knows its own config, so showing them isn't a leak. Topology, UE distances and traffic stay hidden, as in L1.
  - the knob schema, built from `KNOBS` in `src/oranllm/sim.py`: descriptions, ranges, and the 120 MHz combined bandwidth budget
  - one natural-language intent
- **Output:** a JSON object with only the knobs the model changes.
- **Scoring:** re-simulate the same environment (same `RngRun`, UEs and traffic) with the proposed knobs, then check the intent.
- **Prompting:** direct answer only. A CoT variant can follow later.

## Intents (v1)

Each intent is stored as a structured spec (metric, slice, comparison,
threshold). The LLM sees a text version of it, and the checker reads the spec.
v1 intents have a **single constraint**, one per task:

| Family | Example | Scenario source (L1 class) |
|---|---|---|
| URLLC reliability | "URLLC p95 delay < X ms" | slice_imbalance (URLLC starved), congestion |
| eMBB throughput | "eMBB mean throughput ≥ X Mbps" | slice_imbalance (eMBB starved), congestion |
| Radio quality | "≥ 90% of UEs with SINR > X dB" | coverage, interference |

**Threshold calibration:** place X between the no-op value and the best value
the oracle found. Keep a task only if the no-op config fails it and at least
one oracle config meets it.

## Oracle (v1)

- The knobs sit on a coarse grid:
  - power in about 3 dB steps
  - per-cell offsets from {0, −6, −12} dB
  - bandwidth pairs within the 120 MHz budget
  - numerologies filtered by the minimum-PRB rule: more than about 7 PRBs per carrier
- Per scenario, simulate a **random sample of about 200–300 grid configs**. There is no local search in v1.
- Call the result the "oracle-found best", not the true optimum.
- The fraction of sampled configs that meet the intent is a free by-product. It is the random-policy success rate and serves as a per-task difficulty score.

## Metrics (v1)

1. **Success rate** (headline): share of tasks where the intent is met after re-simulation. Wilson CI, plus exact McNemar against the base model, from `src/oranllm/stats.py`.
2. **Validity rate**: the JSON parses, values are in range, the bandwidth budget holds, and the PRB rule holds.
3. **Normalised gain**: (LLM − no-op) / (oracle − no-op) on the intent metric. This gives partial credit.

**Baselines:** no-op, random valid config, oracle.

## Milestones (v1, one commit each)

- **M0: feasibility probe** (simulation only, runs on the laptop)
  - Environment stays fixed: with the same `RngRun`, changing bandwidth or numerology must not move UEs or change traffic.
  - Knob sensitivity: sweep one knob at a time and confirm each knob moves the KPIs. In particular, check that the `Qos` scheduler isn't behaving like RR.
  - Noise: are the KPIs near a threshold stable at `simTime=800ms`, or does L2 need longer runs?
  - Timing: how long one sim takes, which sets the oracle budget. The target is about 80–100 tasks × about 300 sims.
- **M1: dataset**
  - `src/oranllm/intents.py`: spec, text rendering, check and score.
  - `src/level2_generate.py`: sample environments, run the no-op, run the oracle, calibrate thresholds, filter.
  - Output: `data/level2/tasks.jsonl`.
- **M2: evaluator**
  - `src/level2_eval.py` with `--models`, `--report` and `--show-prompt`, plus the baselines.
  - The user runs the LLMs on the GPU machine.

## Deferred to later versions

These are added one at a time after v1 has results:

- Closed-loop control: up to 3 rounds with KPM feedback, which is the actual xApp loop.
- Infeasible intents, where the model should reject the intent.
- Multi-constraint intents, e.g. "URLLC delay < X **and** keep eMBB ≥ Y".
- An energy intent: minimise power while keeping the current QoS, using the `normal` scenarios.
- A CoT prompting variant.
- Oracle local search around the best random configs.
- Extra metrics:
  - parsimony (number of knobs changed)
  - no-harm (the other slice didn't get worse)
  - right knob family for the root cause, which links L2 accuracy back to L1
- Extra baselines and ablations:
  - a rule table (root cause → knob) given the true label
  - giving the LLM the true diagnosis, to separate interpretation errors from decision errors
