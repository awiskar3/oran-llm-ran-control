# Completed near-boundary L1 stress evaluation

All 19 local configurations completed 96 cases, 24 per fault class. Raw answers, frozen gold scores, prompt/parser/source identity and model-manifest bindings were independently checked. The normal class is absent from the targets but remains an allowed model response. Primary metrics and all cases remain frozen.

| Configuration | Balanced accuracy | Macro-F1 | Invalid | BA on common 94-case sensitivity |
|---|---:|---:|---:|---:|
| gemma2-2b-oransight | 0.2500 | 0.1000 | 0.0000 | 0.2500 |
| gemma2-2b-tele | 0.2812 | 0.1546 | 0.0000 | 0.2812 |
| gemma2-2b | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| gemma3-12b | 0.2396 | 0.0966 | 0.0000 | 0.2386 |
| gemma3-4b | 0.2500 | 0.1000 | 0.0000 | 0.2500 |
| llama3-8b | 0.1979 | 0.0826 | 0.0000 | 0.1932 |
| llama3.1-8b-oransight | 0.0312 | 0.0500 | 0.0000 | 0.0312 |
| llama3.1-8b | 0.2604 | 0.1342 | 0.0000 | 0.2623 |
| llama3.2-1b-tele | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| llama3.2-1b | 0.2500 | 0.1000 | 0.0000 | 0.2500 |
| phi3.5-mini-oransight | 0.1250 | 0.0833 | 0.5000 | 0.1250 |
| phi3.5-mini | 0.2500 | 0.1000 | 0.0000 | 0.2500 |
| phi4-14b | 0.1667 | 0.1651 | 0.0000 | 0.1581 |
| qwen2.5-7b-oransight | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| qwen2.5-7b | 0.1250 | 0.1043 | 0.0000 | 0.1203 |
| qwen3-4b-thinking | 0.0000 | 0.0000 | 1.0000 | 0.0000 |
| qwen3-4b | 0.2500 | 0.1000 | 0.0000 | 0.2500 |
| qwen3-8b | 0.2188 | 0.0905 | 0.0000 | 0.2159 |
| tele-llama3-8b | 0.2500 | 0.1000 | 0.0000 | 0.2500 |

Balanced accuracy and macro-F1 average over the four represented fault classes, so perfect fault diagnosis scores 1.0. Kappa and allowed-output diagnostics use the full five-label taxonomy. A constant prediction of one fault obtains 0.25 on this split, while an all-normal prediction obtains zero. Uniform random selection from all five allowed labels has expected accuracy 0.20; the 0.25 constant-fault score is not evidence of reading the telemetry. No alternative output restriction is imposed on any model.

Observed balanced accuracy spans 0 to 0.28125. Tele-Gemma has the highest point estimate in this finite split; this selected descriptive ranking does not establish superiority across 19 models. Phi-4 scores 0.1667 despite strong any-fault detection on the separate prevalence split. Qwen-2.5-7B scores 0.125 here despite 0.3233 on balanced main L1. These are different populations, not paired repeated measurements or proof that one specific severity change caused the difference.

Phi ORANSight produces 48/96 invalid outputs, and thinking Qwen produces 96/96 invalid outputs under the unchanged 128-token contract. The released Phi artifact and its separate configuration sensitivity remain distinct experiments.

Per-class Wilson intervals and 10,000-replicate deterministic class-stratified bootstrap intervals for balanced accuracy and macro-F1 are recorded in `l1_stress_borderline_analysis.json` and `l1_stress_borderline.csv`. For constant predictions the stratified empirical bootstrap can degenerate; this reflects conditioning on the observed outputs and fixed class sizes, not certainty on new seeds, populations or prompts. No additional confirmatory pairwise family is inferred from these descriptive stress scores.

Physical validation records six overlapping necessary symptom screens. Two slice-imbalance cases lose their necessary screen after numeric display rounding. The uniform, post-hoc visibility sensitivity removes exactly those same two cases from every model, retaining 94 cases and using class-balanced metrics. It is not a relabeling, human adjudication or replacement of the 96-case primary result. Expert review remains pending.

Reproduce: `.venv/bin/python scripts/phase1_analyze_stress.py --split borderline`. Deterministic error witnesses and complete error counts are in `l1_borderline_failure_examples.json`; they illustrate observed failures without independently establishing causal gold correctness. Combined-cause evaluation and the final full-model controls remain unfinished.
