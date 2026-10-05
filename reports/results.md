# Results

This report summarizes the completed Level 1 interpretation evaluation, Level 2 v1 single-shot control evaluation, and Level 2 v2 difficulty-weighted analysis. Results are reported after the evaluation-hardening pass and re-query of replies that reached the original token budgets. Where available, the scores recorded during the original run are retained alongside the revised scores.

## 1. Level 1 — KPM interpretation

Level 1 evaluates whether an LLM can diagnose the network state from a per-UE E2SM-KPM report. The dataset contains 200 scenarios, balanced across five labels: normal, congestion, coverage, interference, and slice imbalance (40 each).

### Headline results

| Model / baseline | Accuracy | Macro F1 | Invalid | Top-label share |
|---|---:|---:|---:|---:|
| Decision tree (5-fold CV) | **0.970** | **0.970** | 0.000 | 0.200 |
| Majority class | 0.200 | 0.067 | 0.000 | 1.000 |
| gemma2-2b-oransight | 0.120 | 0.070 | 0.000 | 0.535 |
| gemma2-2b-tele | 0.140 | 0.092 | 0.170 | 0.687 |
| gemma2-2b | 0.200 | 0.068 | 0.000 | 0.985 |
| llama3.1-8b-oransight | 0.200 | 0.067 | 0.000 | 0.995 |
| llama3.1-8b | 0.140 | 0.066 | 0.000 | 0.815 |
| llama3.2-1b-tele | 0.200 | 0.067 | 0.000 | 1.000 |
| llama3.2-1b | 0.120 | 0.047 | 0.000 | 0.825 |
| phi3.5-mini-oransight | 0.200 | 0.088 | 0.290 | 1.000 |
| phi3.5-mini | 0.215 | 0.139 | 0.000 | 0.775 |
| qwen2.5-7b-oransight | 0.200 | 0.067 | 0.000 | 1.000 |
| qwen2.5-7b | **0.275** | **0.190** | 0.000 | 0.895 |
| qwen3-4b | 0.200 | 0.067 | 0.000 | 1.000 |

Qwen2.5-7B was the strongest evaluated LLM, with 27.5% accuracy and macro F1 0.190. This is only modestly above the 20% majority-class baseline; uniform random guessing would also have 20% expected accuracy on this balanced five-class task. In contrast, a five-fold cross-validated decision tree reached 97.0% accuracy and macro F1 0.970. The feature table is highly separable by a simple classifier. However, because UE count is a known confound in the v1 dataset, the decision tree's 97.0% accuracy cannot be interpreted as evidence that the non-confounded KPM signal alone is this separable. The LLM results nevertheless show poor and highly collapsed behavior on the benchmark as currently constructed.

The current report also contains a cell-count-only leakage check, which obtains 14.0% accuracy. This should not be confused with the known UE-count leakage issue documented for the v1 Level 1 dataset. The displayed report exposes UE count, and class-dependent UE-count ranges remain a known limitation of this dataset. A future Level 1 v2 dataset is planned to use a shared UE range, per-cell load, balanced UE-count bins, and a dedicated UE-count leakage baseline.

### Mode collapse

A major Level 1 failure mode is prediction collapse rather than fine-grained diagnosis. The `top_label` statistic measures the fraction of parseable predictions assigned to the model's most common label.

Several models have `top_label` values near or equal to 1.0. Gemma2-2B has 0.985, Llama3.1-8B-ORANSight 0.995, and Llama3.2-1B-Tele, Qwen2.5-7B-ORANSight and Qwen3-4B each reach 1.000. Thus, an accuracy near 0.20 for these models should not be interpreted as successful five-way diagnosis: on this balanced dataset, repeatedly predicting one class can itself yield approximately 20% accuracy.

Even the strongest LLM, Qwen2.5-7B, remains highly concentrated, with a top-label share of 0.895. Its 27.5% accuracy therefore does not imply balanced diagnostic competence across the five conditions.

### Fine-tuned models versus base models

| Fine-tuned model | Base | Base accuracy | Fine-tuned accuracy | McNemar p | Holm p |
|---|---|---:|---:|---:|---:|
| gemma2-2b-oransight | gemma2-2b | 0.200 | 0.120 | 0.060 | 0.360 |
| gemma2-2b-tele | gemma2-2b | 0.200 | 0.140 | 0.182 | 0.549 |
| llama3.1-8b-oransight | llama3.1-8b | 0.140 | 0.200 | 0.175 | 0.549 |
| llama3.2-1b-tele | llama3.2-1b | 0.120 | 0.200 | 0.060 | 0.360 |
| phi3.5-mini-oransight | phi3.5-mini | 0.215 | 0.200 | 0.826 | 0.826 |
| qwen2.5-7b-oransight | qwen2.5-7b | 0.275 | 0.200 | 0.137 | 0.549 |

None of the six fine-tuned/base comparisons is statistically significant after Holm correction. The results therefore provide no evidence that the evaluated telecom/O-RAN fine-tunes consistently improve KPM interpretation over their corresponding base models.

### As-run versus revised evaluation

Most Level 1 models are unchanged by the re-query/evaluation-hardening pass. The largest change is Gemma2-2B-Tele: accuracy rises from 0.095 to 0.140 while the invalid rate falls from 0.550 to 0.170, with 125 predictions changing. This model frequently used the entire original 12-token budget, so its original score was strongly affected by answer completion and format behavior.

Phi3.5-Mini changes from 0.235 to 0.215 accuracy with 16 changed predictions. All other models retain the same accuracy as their recorded as-run result.

These changes reinforce the need to distinguish answer-generation/format limitations from diagnostic reasoning failures.

## 2. Level 2 v1 — single-shot knob control

Level 2 evaluates whether an LLM can choose RAN control knobs that cause a re-simulated network to satisfy an intent without causing unacceptable harm to another slice. The frozen v1 dataset contains 60 tasks: 15 each for congestion, coverage, interference, and slice imbalance. The intents comprise 21 SINR/coverage, 20 eMBB delivery, and 19 URLLC delay tasks.

A success means that the target intent is met after re-simulation and no other slice loses more than five percentage points of delivered traffic.

### Headline results

| Model / baseline | Success | Valid | Gain |
|---|---:|---:|---:|
| No-op | 0.000 | 1.000 | 0.000 |
| Random oracle candidate (expected) | 0.091 | 1.000 | -0.144 |
| Oracle best | 0.950 | 1.000 | 1.000 |
| Oracle minimal | **1.000** | 1.000 | 0.961 |
| gemma2-2b-oransight | 0.183 | 1.000 | 0.139 |
| gemma2-2b-tele | 0.067 | 0.367 | 0.059 |
| gemma2-2b | 0.200 | 0.950 | **0.279** |
| llama3.1-8b-oransight | 0.033 | 0.233 | 0.004 |
| llama3.1-8b | 0.083 | 0.750 | 0.119 |
| llama3.2-1b-tele | 0.000 | 0.000 | 0.000 |
| llama3.2-1b | 0.000 | 0.000 | 0.000 |
| phi3.5-mini-oransight | 0.067 | 0.383 | 0.150 |
| phi3.5-mini | 0.100 | 0.600 | 0.064 |
| qwen2.5-7b-oransight | 0.117 | 0.950 | 0.030 |
| qwen2.5-7b | **0.267** | 0.933 | 0.240 |
| qwen3-4b | 0.183 | 0.850 | 0.101 |

Qwen2.5-7B again produces the highest LLM success rate at 26.7%. Gemma2-2B follows at 20.0%, while Gemma2-2B-ORANSight and Qwen3-4B each reach 18.3%.

The expected success of a randomly selected oracle candidate is 9.1%, whereas the oracle-best and oracle-minimal baselines reach 95.0% and 100%, respectively. Thus, the simulator contains feasible control actions for nearly all tasks, but even the strongest LLM succeeds on only about one quarter of them.

### Fine-tuned models versus base models

| Fine-tuned model | Base | Base success | Fine-tuned success | McNemar p | Holm p |
|---|---|---:|---:|---:|---:|
| gemma2-2b-oransight | gemma2-2b | 0.200 | 0.183 | 1.000 | 1.000 |
| gemma2-2b-tele | gemma2-2b | 0.200 | 0.067 | 0.039 | 0.211 |
| llama3.1-8b-oransight | llama3.1-8b | 0.083 | 0.033 | 0.453 | 1.000 |
| llama3.2-1b-tele | llama3.2-1b | 0.000 | 0.000 | 1.000 | 1.000 |
| phi3.5-mini-oransight | phi3.5-mini | 0.100 | 0.067 | 0.754 | 1.000 |
| qwen2.5-7b-oransight | qwen2.5-7b | 0.267 | 0.117 | 0.035 | 0.211 |

No fine-tuned/base difference remains significant after Holm correction. Gemma2-2B-Tele and Qwen2.5-7B-ORANSight have lower success than their base models and nominal uncorrected p-values below 0.05, but these differences do not survive correction for the six paired comparisons.

Consequently, the results should not be described as statistically significant degradation. They instead show that this experiment provides no statistically significant evidence of a fine-tuning advantage, while the observed point estimates frequently favor the base models.

### As-run versus revised evaluation

The evaluation-hardening and re-query pass materially affects a subset of models but leaves several of the strongest models unchanged. Gemma2-2B, Gemma2-2B-ORANSight, Qwen2.5-7B, Qwen2.5-7B-ORANSight and Qwen3-4B retain their original success and validity results.

Examples of larger changes include Phi3.5-Mini-ORANSight, whose validity increases from 0.083 to 0.383 and success from 0.000 to 0.067, and Llama3.1-8B-ORANSight, whose validity increases from 0.133 to 0.233 and success from 0.000 to 0.033. These comparisons show why the as-run values are retained: parser robustness and token-budget effects can alter measured performance for models that struggle to produce the requested answer format.

## 3. Level 2 v2 — difficulty-weighted evaluation

Level 2 v2 uses the same 60 questions and therefore the same model answers as v1, but weights each task according to simulator-derived difficulty. For a task with `k` successful oracle configurations among `n` evaluated configurations,

`w = -log2((k + 1) / (n + 2))`.

The weighting gives greater importance to tasks for which fewer candidate configurations satisfy the intent. It measures simulator-derived control difficulty and should not be interpreted as a direct measure of LLM-perceived difficulty.

### Headline weighted results

| Model / baseline | Unweighted success | Weighted success | Skill vs random |
|---|---:|---:|---:|
| No-op | 0.000 | 0.000 | — |
| Random oracle candidate (expected) | 0.091 | 0.075 | 0.000 |
| Oracle best | 0.950 | 0.951 | — |
| Oracle minimal | 1.000 | 1.000 | — |
| gemma2-2b-oransight | 0.183 | 0.149 | 0.080 |
| gemma2-2b-tele | 0.067 | 0.065 | -0.011 |
| gemma2-2b | 0.200 | **0.199** | **0.134** |
| llama3.1-8b-oransight | 0.033 | 0.035 | -0.043 |
| llama3.1-8b | 0.083 | 0.066 | -0.010 |
| llama3.2-1b-tele | 0.000 | 0.000 | -0.081 |
| llama3.2-1b | 0.000 | 0.000 | -0.081 |
| phi3.5-mini-oransight | 0.067 | 0.047 | -0.030 |
| phi3.5-mini | 0.100 | 0.090 | 0.016 |
| qwen2.5-7b-oransight | 0.117 | 0.096 | 0.023 |
| qwen2.5-7b | **0.267** | **0.223** | **0.159** |
| qwen3-4b | 0.183 | 0.186 | 0.121 |

Qwen2.5-7B remains the strongest model after difficulty weighting, with weighted success 0.223. Gemma2-2B follows at 0.199 and Qwen3-4B at 0.186. The expected random-oracle weighted success is 0.075.

The weighting therefore does not overturn the main v1 conclusion. The strongest general-purpose base models remain ahead of the evaluated telecom/O-RAN fine-tunes, while absolute control success remains far below the oracle ceiling.

The task set contains 6 easy, 37 medium, and 17 hard tasks under the v2 difficulty tiers. Qwen2.5-7B succeeds on 50% of easy tasks, 27% of medium tasks, and 18% of hard tasks. This provides additional evidence that its advantage is not limited entirely to the easiest tasks, although performance remains low in absolute terms.

### Fine-tuned models versus base models under weighting

The weighted analysis leads to the same statistical conclusion as the unweighted v1 analysis. No fine-tuned/base comparison is significant after Holm correction.

For example, Qwen2.5-7B falls from weighted success 0.223 to 0.096 for its ORANSight counterpart, while Gemma2-2B falls from 0.199 to 0.149 for Gemma2-2B-ORANSight. The nominal differences are not sufficient to establish a statistically significant degradation after correction.

The ranking is also broadly stable under the report's alternative weighting sensitivity checks, suggesting that the main conclusion is not an artifact of one exact smoothing or weighting formula.

## 4. Failure analysis

### 4.1 Level 1: collapse rather than diagnosis

Level 1 failures are dominated by mode collapse. Multiple models produce almost the same diagnosis for every KPM report. This behavior can yield approximately 20% accuracy on the balanced five-class dataset while providing little useful discrimination among network states.

This is particularly important when interpreting the fine-tuned models. A model scoring 0.20 is not necessarily demonstrating meaningful O-RAN interpretation; its `top_label` and per-class recall must be considered alongside accuracy.

### 4.2 Level 2: answer-format failure versus wrong control decisions

Level 2 exposes two distinct kinds of failure.

**Format/validity failure** occurs when the model does not produce a usable knob configuration. Examples include no JSON object, truncated JSON, malformed values, unsupported keys, or values that violate the explicitly stated knob constraints. The revised parser repairs limited JSON syntax errors and ignores made-up keys where possible, but it never guesses knob values or accepts out-of-range settings.

This problem is severe for some models. Both Llama3.2-1B variants have zero valid answers in the revised v1 results. Gemma2-2B-Tele is valid on 36.7% of tasks, Phi3.5-Mini-ORANSight on 38.3%, and Phi3.5-Mini on 60.0%. Phi3.5-Mini-ORANSight also frequently reaches the token limit and sometimes copies the prompt's example rather than producing a task-specific action.

**Wrong-decision failure** is different: the answer is syntactically and semantically valid as a knob configuration, but re-simulation shows that it does not safely achieve the requested intent.

This is the dominant limitation for several stronger models. Gemma2-2B-ORANSight produces valid answers on 100% of tasks but succeeds on only 18.3%. Gemma2-2B is valid on 95.0% but succeeds on 20.0%. Qwen2.5-7B-ORANSight is valid on 95.0% but succeeds on only 11.7%, and Qwen2.5-7B is valid on 93.3% while succeeding on 26.7%.

Therefore, low Level 2 performance cannot be explained solely by JSON formatting. For the strongest format-compliant models, most failures are genuine control failures: the proposed knobs are allowed by the interface but do not produce the required safe network outcome after simulation.

## 5. Overall findings

Across interpretation and decision making, the completed evaluations support four main findings.

1. **The evaluated LLMs remain weak at simulator-grounded O-RAN reasoning.** The best Level 1 LLM reaches 27.5% accuracy while a simple decision tree reaches 97.0%, and the best Level 2 LLM succeeds on 26.7% of tasks despite an oracle ceiling of 95–100%.

2. **Domain fine-tuning does not provide a demonstrated advantage in these evaluations.** None of the six paired fine-tune/base comparisons is statistically significant after Holm correction in either Level 1 or Level 2. Point estimates often favor the corresponding general-purpose base model.

3. **Failure mechanisms differ by level and model.** Level 1 is strongly affected by mode collapse. Level 2 contains both answer-format failures and genuine decision failures; high validity does not imply successful control.

4. **The main Level 2 conclusion is robust to simulator-derived difficulty weighting.** Qwen2.5-7B remains the strongest evaluated model after weighting, followed by Gemma2-2B and Qwen3-4B, while absolute performance remains far below the oracle baselines.

These findings characterize the current maturity of the evaluated models rather than establishing that LLM-based RAN control is impossible. The benchmark is intentionally simulator-grounded: Level 1 requires interpretation of observable KPMs, while Level 2 judges proposed actions by their consequences after re-simulation rather than by textual plausibility alone.

The Level 1 v1 results should additionally be interpreted with the documented UE-count leakage limitation in mind. A leakage-controlled Level 1 v2 dataset is therefore required before making stronger claims about general KPM diagnostic ability.
EOFcat > reports/results.md <<'EOF'
