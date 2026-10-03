# Level 2 v2 design: difficulty-weighted scoring

Date: 2026-10-02. Status: **implemented 2026-10-03 on branch `level2-v2`** (see "Implementation" at the end). The v1 dataset and scorer stay frozen. This file records the design agreed in discussion, the statistical risks we checked against the v1 data, and how the design handles each one. Everything below has to be fixed **before** any v2 LLM run (see R9).

## Why change v1

In v1, each network gets one goal. The generator builds a pool of every goal that the network as-is fails and that at least one oracle config meets robustly without harm. It then picks one goal from the pool at random (`choose_intent` in `src/level2_generate.py`). This has two problems:

- **Every question counts the same.** A goal that 11 of 53 configs reach counts as much as one that only 1 of 55 reaches.
- **The random pick is sensitive to the machine.** A small simulation drift between machines changes the pool, and the seeded pick then lands on a different goal. This happened in 8 of 57 shared tasks between the Linux and Mac datasets (see `cross_machine_repro.md`).

## The design

1. **Goal pool per network.** Same rule as v1: the no-op robustly fails the goal, and some oracle config robustly meets it without harm. On the v1 networks the pool has 173 goals over 60 networks (1–9 per network; 25 networks have only 1).
2. **Difficulty from the oracle count.** For each goal, k is the number of the network's oracle configs (n, 49–55 in v1) that succeed, meaning they meet the goal without harm.
   - The weight is the surprisal of a blind pick: **w = −log₂((k + 1) / (n + 2))**.
   - The difficulty measure and the weight are the same number. There are no bins and no separate weight table.
   - The +1/+2 is Laplace smoothing; see R2.
3. **One goal per network, the same question set for every model.**
   - The draw is seeded and fixed before any model runs. It never depends on model outputs.
   - Same questions for every model keeps the comparisons paired and removes luck-of-the-draw variance.
   - Optional: a difficulty quota, for example a minimum number of goals with k/n < 5%. It would be met by a seeded matching of networks to quota slots. On the v1 pool with fixed threshold rungs, an even 5/5/5 per environment type (easy ≥ 20%, medium 5–20%, hard < 5% of configs passing) is not achievable: coverage has only 2 networks with any easy goal. 2/8/5 per type is achievable. Per-network thresholds taken from each network's oracle distribution (e.g. the values that 30% / 10% / 3% of configs reach) would make every tier exist on every network, at no extra simulation cost.
4. **Scoring is unchanged per answer.** Validate, merge, re-simulate, then `met`, `harm`, `success`, `robust` and `gain` exactly as in v1. New per-question columns: k, n, w and **score = w × success**. A model's **weighted score = Σ w·success / Σ w**. All models face the same Σ w, so scores compare directly.
5. **Reference points.**
   - The **random guesser** picks one oracle config blindly, so its expected score is Σ w·(k/n) / Σ w.
   - **Skill** = (S − S_rand) / (1 − S_rand) shows how far above blind guessing a model is (R7).
   - The v1 baselines (no-op, oracle best, oracle minimal) stay.

## Worked example (v1 data, two fixed strategies instead of LLMs)

The "models" are fixed strategies whose answers are oracle configs that were already simulated, so every pass and fail is a real simulation result.
- **A** raises `totalTxPower` to the highest sweep value (44 or 46 dBm).
- **B** widens the carrier of the goal's slice by the largest step that was simulated.

| # | Network | Goal | k / n | w | A: success | A: score | B: success | B: score |
|---|---|---|---|---|---|---|---|---|
| Q1 | interference-12 | ≥ 90% of UEs at SINR ≥ 25 dB | 1 / 55 | 4.83 | no | 0 | no | 0 |
| Q2 | congestion-15 | URLLC delay ≤ 2 ms | 1 / 49 | 4.67 | no | 0 | no | 0 |
| Q3 | slice_imbalance-14 | eMBB delivers ≥ 70% | 3 / 51 | 3.73 | no | 0 | yes | 3.73 |
| Q4 | slice_imbalance-20 | eMBB delivers ≥ 90% | 4 / 53 | 3.46 | no | 0 | yes | 3.46 |
| Q5 | coverage-1 | ≥ 90% of UEs at SINR ≥ 0 dB | 4 / 52 | 3.43 | yes | 3.43 | no (harm: eMBB 16% → 7%) | 0 |
| Q6 | coverage-3 | eMBB delivers ≥ 80% | 6 / 53 | 2.97 | yes | 2.97 | no | 0 |
| Q7 | congestion-1 | URLLC delay ≤ 5 ms | 9 / 52 | 2.43 | no | 0 | yes | 2.43 |
| Q8 | slice_imbalance-2 | URLLC delay ≤ 2 ms | 11 / 53 | 2.20 | no | 0 | yes | 2.20 |

| Model | Correct | Unweighted | Points | Σ w | **Weighted** |
|---|---|---|---|---|---|
| Random guesser (expected) | 0.74 / 8 | 0.093 | 2.14 | 27.73 | **0.077** |
| A | 2 / 8 | 0.250 | 6.40 | 27.73 | **0.231** |
| B | 4 / 8 | 0.500 | 11.82 | 27.73 | **0.426** |

On all 60 v1 networks, strategy A scores 13/60 = 0.217 unweighted and 0.208 weighted. The random guesser scores 0.091 unweighted and 0.075 weighted.

## Risks to validity and how the design handles them

Every number below is from the v1 data (`data/level2/tasks.jsonl` and the collaborator's `origin/awiskar-v1-knob-work`).

**R1. "Difficulty" is relative to our oracle sample, not to a reasoning agent.**
- *Risk.* The 52 configs are a one-knob-at-a-time sweep around the current knobs plus about 30 random changes. A goal that needs one obvious knob can still have a small k, because most random configs move the wrong knobs. So "few configs work" is not quite "hard for an expert".
- *Evidence.* The weight correlates only moderately with the size of the minimal robust fix: Spearman ρ = 0.29 (p = 0.02) between w and `oracle.minimal_n_changed`.
- *Handling.*
  - Define the weight in the write-up as "rarity among plausible configs".
  - Always report the unweighted success next to the weighted score.
  - Once enough models have been run (roughly 10 or more), fit a Rasch or 2PL item-response model on the model × question success matrix as a post-hoc check. Compare the fitted item difficulties with w (Spearman). This is the standard way to estimate item difficulty from test-takers (Rodriguez et al. 2021; Polo et al. 2024). With only the 4 models we have now, it cannot be fitted reliably.

**R2. Small counts are noisy, and selection makes them optimistic.**
- *Risk.* A goal enters the pool only if at least one config meets it robustly, so k ≥ 1 by construction. When k = 1 (10 of 60 v1 tasks), the single passing config may be a lucky near-threshold pass, and one config flipping changes the raw −log₂(k/n) by a full point.
- *Handling.*
  - Laplace smoothing, (k + 1) / (n + 2), shrinks the extremes: k = 1 gives w = 4.8 instead of 5.7.
  - Sensitivity analysis: recompute with k = number of *robust* successes. It differs from the plain count in 16 of 60 tasks, but strategy A's weighted score moves only from 0.208 to 0.207.
  - Optional, if the post-hoc check suggests a problem: re-simulate the k passing configs at the noise-probe start shifts and count only configs that pass in every run. The cost is 3k extra simulations per goal.

**R3. Weights are confounded with environment type and goal family.**
- *Evidence.* Mean w is 3.03 for congestion against about 3.65 for the other three environment types. By family it is 3.08 for `urllc_delay`, 3.55 for `embb_delivery` and 3.81 for `sinr_coverage`. So weighting partly re-weights domains, not only difficulty: a model that is strong on congestion is pulled down a little.
- *Decision.* Keep the design balanced, with an equal number of networks per environment type (15 each in v1). Then the raw weighted score is the headline, and per-environment and per-family tables are always shown.
  - On the balanced 60 tasks, normalising weights so that each environment type has the same total changes strategy A's score only from 0.208 to 0.199.
- *Pitfall found.* On an unbalanced subset, environment normalisation is dangerous. On the 32 networks where strategy B was simulated (only 4 of them coverage), normalising turned A < B (0.114 vs 0.142) into A > B (0.178 vs 0.091), because 4 coverage tasks got a quarter of the total weight. Rule: **never re-normalise on a subset.** Compare models only on the full, pre-registered question set.

**R4. The question set must not depend on the models.**
- *Handling.* The goal per network (and the quota matching, if used) comes from a seeded draw written into the v2 dataset file before any LLM run. Models never see other models' questions, and nothing is re-drawn after looking at results.

**R5. Precision.**
- *Evidence.* Weights shrink the effective sample size by Kish's formula n_eff = (Σw)² / Σw². In v1 it is **56.6 of 60** with −log₂ weights (range 1.92–4.83), so weighting costs almost no precision. The more literal choice w = n/k would drop n_eff to 36.4, which is another reason to use the log.
- *Handling.* The 95% CI of a weighted score is a percentile bootstrap over networks (10,000 resamples). With one question per network the questions are independent, so a plain bootstrap is correct. If v2 ever asks several goals per network, resample networks as clusters instead.
- *Example.* Strategy B on 32 networks scores 0.142 weighted, with 95% CI [0.034, 0.268]. With 30–60 questions the intervals are wide, so per-tier sub-results should be treated as descriptive, not tested.

**R6. Fine-tuned vs. base comparison.**
- *Handling.*
  - The test is a paired **sign-flip permutation test** on d_i = w_i · (success_ft,i − success_base,i). It is exact: it enumerates all 2^m sign patterns of the m discordant tasks, falling back to 100,000 random flips if m > 20. With equal weights it reduces to the exact McNemar test that v1 already uses, so the two are consistent.
  - Apply the Holm correction across the model pairs (currently 2) and report both the weighted and the unweighted p-value.
  - These choices follow the paired-difference recommendations of Miller (2024) and Dror et al. (2018).
- *Example.* A vs. B on 32 networks: 7 discordant tasks, weighted p = 0.70, unweighted McNemar p = 1.00. That is no evidence of a difference, as expected from 7 discordant tasks.

**R7. Scores near chance.**
- *Risk.* Absolute scores are low (a blind pick already reaches 0.075), so raw differences are hard to read.
- *Handling.* Report skill = (S − S_rand) / (1 − S_rand) next to S. For strategy A on all 60 networks, the skill is 0.14.

**R8. Machine dependence of the weights.**
- *Evidence.* On the 49 tasks where both machines have the same intent, k is identical in 35, differs by 1 in 12 and by 2 or 6 in one task each. The weight difference has a median of 0.00, a 90th percentile of 0.42 and a maximum of 1.00.
- *Handling.* Compute the weights once, on the machine that generates the dataset, and store k, n and w in each task. The evaluator never recomputes them. Re-simulation of model answers should run on the same platform (Linux) that produced the dataset.

**R9. Researcher degrees of freedom.**
- *Risk.* Choosing the weight formula, smoothing, normalisation or quota after seeing results could tilt the comparison.
- *Handling.* Fix all of these in this file before the first v2 LLM run. Then always report the same sensitivity set alongside the headline:
  - unweighted success;
  - 1/2/3 tier weights;
  - k from robust successes.

  On strategy A these give 0.217, 0.206 and 0.207 against the headline 0.208, so the conclusions should not hinge on the formula.

**R10. Answer randomness.** Decoding is greedy with a fixed seed (`src/oranllm/llm.py`) and the simulator is deterministic on one platform, so each question has exactly one answer and one outcome. Sampling noise is therefore not included in the CIs. If sampled decoding is ever used, run several samples per question and average per question before weighting.

## Implementation sketch (when v2 starts)

- `src/level2_generate.py`:
  - keep the whole goal pool per network, with each goal's k, n, w and noise margin;
  - add a separate seeded selection step that writes the frozen question set.
- `src/level2_eval.py`:
  - add the w and score columns to the per-question output;
  - add weighted score, skill and the random guesser to the summary;
  - keep the unweighted columns and the sensitivity rows.
- `src/oranllm/stats.py`: add the weighted sign-flip permutation test, the percentile bootstrap and the Holm correction.
- ~~Open choice for v2: fixed threshold rungs (as now) or per-network thresholds from each network's oracle distribution (design step 3).~~ Decided 2026-10-03: fixed rungs (see Implementation).

## Simulation needs for v2 (noted 2026-10-02, to do in v2)

**No new simulations needed for the weighting itself.** The goal pool, k, n and w for the 60 v1 networks, the per-network thresholds and the frozen question set are all computed from cached results. A check on 2026-10-02 rebuilt all 173 pool goals from `data/sim_cache/` with 0 cache misses.

**Simulations needed for other v2 items:**

| Item | What runs | Rough cost |
|---|---|---|
| Evaluating each model (as in v1) | 1 re-simulation per question per model | 60 sims per model, on the GPU machine |
| More networks for power (e.g. 30 per environment type) | Full generation for the new networks only | ~13 h with the default build, ~3–4 h optimized |
| L1 UE-count leak fix | L1 regeneration | ~1 h |
| Optional k = 1 re-check (R2) | 3 start-shift runs per passing config | a few hundred sims |
| Machine-insensitive generation (e.g. a pinned Docker toolchain) | Regenerate everything inside it | a full generation |

**The cache is required to build the v2 pool.**
- *Where it lives.* `data/sim_cache/` (38 MB, ~4,100 results) exists only on the dev laptop and isn't in git.
- *Why it's required.* `tasks.jsonl` can't replace it: it stores oracle results only for the goal v1 picked, and not the per-UE reports that the other goals' metrics and the no-harm check need.
- *How it gets lost.* The cache key includes the simulator source, so any edit to `sim/oran-kpm-scenario.cc` invalidates it, as would deleting the directory. Either forces a ~13 h re-run.
- *First v2 step, before touching the simulator:* archive the cache, e.g. as a GitHub release asset, or compute the v2 goal pool and commit it.

## References

- E. Miller, [Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations](https://arxiv.org/abs/2411.00640), 2024: paired differences, clustered standard errors.
- R. Dror et al., [The Hitchhiker's Guide to Testing Statistical Significance in NLP](https://aclanthology.org/P18-1128/), ACL 2018: choosing significance tests, permutation tests.
- P. Rodriguez et al., [Evaluation Examples are not Equally Informative: How should that change NLP Leaderboards?](https://aclanthology.org/2021.acl-long.346/), ACL 2021: IRT item difficulty for leaderboards.
- F. M. Polo et al., [tinyBenchmarks: evaluating LLMs with fewer examples](https://proceedings.mlr.press/v235/maia-polo24a.html), ICML 2024: IRT on LLM benchmarks.
- [Lost in Benchmarks? Rethinking LLM Benchmarking with Item Response Theory](https://arxiv.org/abs/2505.15055), 2025: IRT-based ability can re-rank models compared with plain accuracy.
- L. Kish, *Survey Sampling*, 1965: the effective sample size of a weighted mean (see e.g. [Q wiki on design effects](https://wiki.q-researchsoftware.com/wiki/Extra_deff)).

## Implementation (2026-10-03)

Choices made for the open points, fixed before any v2 LLM run (R9):

- **Thresholds: fixed rungs, as in v1. Final (decided with the user on 2026-10-03).** No per-network thresholds and no difficulty quota. Reasons:
  - The weight already measures how hard a fixed threshold is. Per-network thresholds would set k/n by construction, so w would collapse into roughly the tier weights instead of being measured.
  - Round thresholds read like real operator intents ("delay ≤ 5 ms", not "≤ 3.7 ms").
  - They keep the questions identical to v1, so v1 answers score in v2 without re-running models.
  - Thresholds taken from oracle results would inherit the machine drift in R8.
  - The cost is an uneven tier mix (6 easy, 37 medium, 17 hard). Per-tier results are descriptive anyway (R5).
- **Question draw: v1's seeded rule** (`choose_intent`: a family, then a threshold, seeded by the task id) applied to the rebuilt pool. The 60 questions, and every oracle row, are therefore identical to v1 (`level2_v2_build.py select` checks this), so answers from v1 runs can be scored in v2 without re-running the models.
- **n** counts all oracle configs, including the rare simulation errors, which count as failures.

Files:

- `src/level2_v2_build.py pool` rebuilds every goal from `data/sim_cache/` and aborts on any cache miss. It writes `data/level2/pool.jsonl` (173 goals, with each config's outcome per goal), which is committed. This answers the cache-loss risk above: the pool and question set can be rebuilt from git alone.
- `src/level2_v2_build.py select` writes `data/level2/tasks_v2.jsonl`: v1 tasks plus `difficulty` (k, k_robust, n, share, w, w_robust, tier, w_tier) and a `pool` summary of the network's goals.
- `src/level2_eval.py` defaults to the v2 file. It adds `w` and `score` to each scored answer, and to the report adds weighted score with bootstrap CI, skill, the weighted sign-flip test with Holm (next to Holm-corrected McNemar), the sensitivity table and success by tier. With `--data data/level2/tasks.jsonl` it prints the v1 report unchanged.
- `src/oranllm/stats.py`: `weighted_score`, `bootstrap_ci`, `signflip_p` (with equal weights it matches exact McNemar on every exact case checked) and `holm`.

Check against this document: 173 goals, 25 networks with a single goal, w from 1.92 to 4.83, n_eff 56.6. Tiers are 6 easy, 37 medium and 17 hard. Scoring strategy A through the evaluator reproduces 0.217 unweighted, 0.208 weighted, 0.206 with tier weights, 0.207 with robust k, skill 0.14, and the random baseline 0.091 / 0.075.
