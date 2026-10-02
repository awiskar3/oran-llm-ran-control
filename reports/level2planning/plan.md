# Level 2 planning: decision making (knob control)

Date: 2026-09-30. Status: v1 complete on the laptop: dataset (60 tasks), evaluator and correctness check are done. Next: model runs on the GPU machine.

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
| 5 | Should per-cell power offsets be able to move UEs between cells? | **Yes.** The simulator now attaches each UE to the strongest cell (TX power incl. offset minus pathloss), not the closest one. The L1 dataset is stale as a result, and that's accepted: it was only an initial test. | With closest-gNB attachment, offsets only changed interference. A correct load-balancing answer ("lower cell X's power to push UEs to cell Y") would have been scored as a failure. |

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
- Difficulty-weighted scoring (v2): weight each question by how rarely the oracle configs meet its goal, with the same question set for every model. Design, worked example and bias checks: `v2_difficulty_weighting.md`.

## M0 findings (2026-09-30)

Full tables are in `m0_probe.md`. Setup: 8 degraded L1 scenarios, 155 simulations, with strongest-cell attachment.

1. **Environment stays fixed.** 133/133 knob variants keep UE positions and offered load identical. Cell association changes only through power: offsets moved 1–3 UEs in 5 variants.
2. **Deterministic.** All 8 base scenarios re-run without the cache give byte-identical KPMs.
3. **Every knob moves the KPIs, and the expected fixes work:**
   - congestion: widening the carriers (e.g. 80/40 MHz) brings URLLC delivery from 0.42–0.67 up to 0.98–0.99
   - coverage: 44 dBm brings eMBB delivery from 0.12–0.19 up to 0.88–0.97
   - interference-2: a −6 dB offset on cell 0 moves 3 UEs and gives full delivery at 0.5 ms URLLC delay
   - slice_imbalance: rebalancing bandwidth or numerology helps, but no single knob fully fixes it (best eMBB delivery 0.88–0.92). Fixing it may need knobs combined.
4. **The `Qos` scheduler crashes in 6 of 8 scenarios.** It's an assertion inside 5G-LENA's scheduler. Where it does run, it behaves like PF.
5. **Measurement window.** Delivered/offered ratios are stable between 800 ms and 1600 ms. Delays under overload keep growing with time, as queues build, so they aren't stationary. 1600 ms also crashed both coverage scenarios in NR RRC cell reselection. Keep 800 ms.
6. **Timing.** Throughput is about 16 s per simulation with 10 parallel workers: 155 sims took 42 min. A median single sim takes 100 s, and up to about 460 s for wide carriers at high numerology. The planned oracle (about 90 tasks × 300 configs) would take about 120 h, so the oracle has to shrink.

### Proposed v1 adjustments (need the user's OK)
- Remove `Qos` from the scheduler choices.
- Keep `simTime=800ms`. Prefer delivered ratio and SINR for intents. Use delay thresholds only where they separate "fixed" from "still overloaded" clearly, e.g. < 5 ms against tens of ms.
- Oracle per task: the one-at-a-time sweep (about 20 configs) plus about 30 random multi-knob configs, about 50 in all. With about 60 tasks that's about 3000 sims, roughly 13 h, one overnight run.

**Approved by the user (2026-09-30):** all three adjustments above.

## M1 design as implemented

- **Code:** `src/oranllm/intents.py` holds the intent families, text, metric, check and gain. `src/level2_generate.py` builds the dataset. `sim.validate_knobs` checks ranges, the 120 MHz budget, at least 8 PRBs per carrier, and one offset per cell.
- **Intent families** (single constraint, round thresholds from a fixed ladder):

  | Family | Metric | Levels |
  |---|---|---|
  | `urllc_delay` | Mean delay over URLLC UEs. A UE that received nothing counts as infinite. | ≤ 1 / 2 / 5 / 10 ms |
  | `embb_delivery` | Total eMBB throughput / total eMBB offered | ≥ 95 / 90 / 80 / 70 % |
  | `sinr_coverage` | Share of all UEs with SINR ≥ X (≥ 90 % required) | X = 25 / 20 / 15 / 10 / 5 / 0 dB |

- **Families per environment type:**
  - congestion: `urllc_delay`, `embb_delivery`
  - coverage: `sinr_coverage`, `embb_delivery`
  - interference: `sinr_coverage`, `urllc_delay`
  - slice_imbalance: the starved slice's family
- **Picking the intent:** among the (family, level) pairs that the no-op fails and at least one oracle config meets, choose a family at random (seeded), then a level at random.
- **Oracle per task:**
  - one-knob-at-a-time sweep, about 22 configs: power 20/28/36/44 dBm; each cell at −6 and −12 dB; 5 bandwidth splits; every valid numerology per carrier; the other schedulers
  - plus 30 random configs, each changing 2–3 knob groups
  - Each task records the best config and the valid config with the fewest knob changes that meets the intent, plus every candidate's metric value and KPM summary. The fraction of candidates that meet the intent is the random-policy baseline.
- **Sampler fixes**, needed so that every no-op config is itself valid:
  - `normal`, `coverage` and `interference` could draw 50 + 80 = 130 MHz, which is over budget. They now draw bw2 within budget.
  - `coverage` power could go down to 18 dBm, below the 20 dBm knob minimum. It's now 20–26 dBm.
- **Target:** 15 tasks per environment type, 60 in all.

## M2 design as implemented

- **Prompt:** L1-style KPM report, current knobs (bandwidths in MHz, offsets as a per-cell list, Cell 1 first), knob schema from `KNOBS`, the 120 MHz budget and the PRB rule with its formula, the intent text. The model answers with a JSON object of only the knobs it changes (`max_tokens` 256).
- **Parsing is lenient on format, strict on values:** the first balanced JSON object in the reply; bandwidths in MHz or Hz; unit suffixes like "100 MHz" are stripped; offsets as a list, a comma string or a `{cell: dB}` map; scheduler names are case-insensitive. The merged knobs must then pass `sim.validate_knobs`.
- **Invalid answers are not applied.** The network keeps its current knobs, so the task counts as a failure with gain 0. A proposal whose simulation crashes counts as the worst metric value.
- **Two phases:** all LLM answers first (appended to `results/level2/<model>.jsonl`), then all valid proposals simulated with `run_many`, and the rows are rewritten with scores. Both phases resume.
- **Gain** is floored at −1 so one catastrophic answer can't dominate the mean.
- **Baselines in the report:** no-op; a random oracle candidate (expected success = `frac_meet`, expected gain = mean candidate gain); oracle best; oracle minimal. Plus success by environment type and by intent family, and McNemar against each model's base.
- **Checked** on the 4 smoke tasks with fake answers: the oracle-minimal knobs, written as LLM JSON, re-simulate to 4/4 success; empty, garbage and over-budget answers are handled.

## Checking whether a proposal is correct (decided 2026-09-30)

Checking a proposal means re-simulating it and testing the intent. That's exact, because the simulator is deterministic. The 4 smoke tasks showed two ways a "pass" could still be wrong, and the user chose two fixes, A and B. Multi-seed checks (C) and right-knob-family checks (D) wait for v2.

**A. No-harm guard.**
- A proposal succeeds only if the intent is met **and** no guarded slice loses more than 5 points of its delivered/offered ratio compared with the no-op.
- Guarded slices: eMBB for `urllc_delay`, URLLC for `embb_delivery`, both for `sinr_coverage`.
- The prompt states the rule as a side constraint.
- The report still shows `met` (the intent alone) and `harmed` (met but not success).
- The generator only keeps intent levels that some oracle config meets without harm, so strict success is always achievable.

**B. Noise band.**
- *What prompted it.* In the M0 and smoke data, changing only the *other* carrier's numerology moved the untouched slice a lot, e.g. eMBB delivery 0.63 → 0.32 or → 0.81 when only the URLLC carrier changed.
- *Is that noise?* To find out, the no-op was re-run with the traffic start shifted by −1, +1 and +2 ms. That changes nothing about the network, only the timing. Delivery moved by ≤ 0.02 and delay by ≤ 5 % (slice_imbalance-1, coverage-1).
- *Conclusion.* The cross-carrier effects are **real coupling** in 5G-LENA, not noise. Both UE types have both carriers configured, so a plausible (unverified) cause is shared control signalling. A single re-simulation is therefore a meaningful check.
- *Measuring noise per task.* The generator re-runs each environment's no-op at those 3 start-time shifts and takes the noise margin from the spread. The unit depends on the family: relative for delay, absolute for delivery, and dB of the 90th-percentile-UE SINR for coverage. There is a floor of 2 % / 0.01 / 0.5 dB.
- *Filtering intents.* An intent level is kept only if:
  - the no-op fails it even with the threshold loosened by the margin, and so do all 3 probes;
  - some oracle config meets it without harm even with the threshold tightened by the margin.
- *What it costs.* 3 extra simulations per environment.
- *What's stored.* `noise.margin` and the probe values go into each task. `oracle.minimal_knobs` is now the minimal *robust* fix.
- *Evaluation.* The model is scored at the plain threshold. The report adds a `robust` column: the share of successes that also clear the threshold by the margin.
- *Example.* On slice_imbalance-1 (eMBB ≥ 80 %, margin 0.01), 2 of the 4 oracle passes (0.805, 0.808) fall inside the band. The minimal robust fix is `numerologyBwp2=0`.

## M1 dataset as generated (2026-10-02)

`data/level2/tasks.jsonl`: 60 tasks, 15 per environment type, 28 with 2 cells and 32 with 3. 16 environments were rejected (`tasks.jsonl.rejected`):
- interference: 11 rejected, mostly because the no-op was already healthy
- slice_imbalance: 5 rejected, mostly because no intent was feasible with margin and without harm

The run took about 18 h of wall-clock time in several sessions (10, 2 and then 6 workers, plus one laptop suspend). Simulations are cached, so every restart was lossless.

| Environment | Intents |
|---|---|
| congestion | `urllc_delay` 14, `embb_delivery` 1 |
| coverage | `sinr_coverage` 8, `embb_delivery` 7 |
| interference | `sinr_coverage` 13, `urllc_delay` 2 |
| slice_imbalance | `embb_delivery` 12, `urllc_delay` 3 |

**Checks:**
- No task has failed simulations among its oracle candidates. The suspend left no damage, because the run was restarted before any slice_imbalance task was written.
- Every no-op config is valid, and the no-op fails every intent.

**Family imbalance:** congestion is almost all `urllc_delay`. Its eMBB-delivery levels are rarely reachable without cutting URLLC delivery, i.e. without failing the no-harm guard. Accepted for v1. Per-family results are in the report.

**Difficulty:**
- The share of the ~52 oracle configs per task that succeed has a median of 0.06 (range 0.02–0.26).
- The minimal robust fix changes 1 knob in 35 tasks, 2 in 22, 3 in 2 and 5 in 1.

**The minimal fixes match the root causes.** This is a useful sanity check on the simulator and the intents:
- congestion: carrier bandwidths (14/15)
- coverage: `totalTxPower`, alone or with one more knob (15/15)
- interference: `cellPowerOffsets` 8, numerology 4, power 3
- slice_imbalance: bandwidth or numerology (15/15)

**Baselines** (`src/level2_eval.py --report`, no LLM):

| | success | met | harmed | robust | gain | knobs changed |
|---|---|---|---|---|---|---|
| no-op | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.0 |
| random oracle candidate (expected) | 0.091 | 0.096 | 0.005 | 0.083 | −0.144 | 2.0 |
| oracle best on the intent metric | 0.950 | 1.000 | 0.050 | 0.933 | 1.000 | 2.1 |
| oracle minimal | 1.000 | 1.000 | 0.000 | 1.000 | 0.961 | 1.5 |

The guard matters in practice: in 3 of 60 tasks (5 %), the config that maximises the intent metric fails the no-harm guard.

Prompts are 2.7–6.4 k characters (≤ about 2.1 k tokens), well inside the 8 k context.
