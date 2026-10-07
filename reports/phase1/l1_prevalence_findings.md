# Completed low-prevalence L1 stress evaluation

All 19 registered local configurations completed the same 300-case split: 270 normal cases and 30 faults (8 interference, 8 slice imbalance, 7 congestion and 7 coverage). Raw replies, extraction, gold-label scores, prompt/parser/source identity and model-manifest bindings were independently checked. This split measures an operational 10% fault-prevalence scenario; it does not replace the balanced main L1 benchmark.

| Configuration | Fault precision | Fault recall | False-alarm rate | Invalid outputs |
|---|---:|---:|---:|---:|
| gemma2-2b-oransight | 0.1000 | 1.0000 | 1.0000 | 0.0000 |
| gemma2-2b-tele | 0.1020 | 1.0000 | 0.9778 | 0.0200 |
| gemma2-2b | undefined | 0.0000 | 0.0000 | 0.0000 |
| gemma3-12b | 0.1017 | 1.0000 | 0.9815 | 0.0000 |
| gemma3-4b | 0.1000 | 1.0000 | 1.0000 | 0.0000 |
| llama3-8b | 0.2397 | 0.9667 | 0.3407 | 0.0000 |
| llama3.1-8b-oransight | 1.0000 | 0.0667 | 0.0000 | 0.0000 |
| llama3.1-8b | 0.1000 | 1.0000 | 1.0000 | 0.0000 |
| llama3.2-1b-tele | undefined | 0.0000 | 0.0000 | 0.0000 |
| llama3.2-1b | 0.1000 | 1.0000 | 1.0000 | 0.0000 |
| phi3.5-mini-oransight | 0.1154 | 0.6000 | 0.5111 | 0.4800 |
| phi3.5-mini | 0.1000 | 1.0000 | 1.0000 | 0.0000 |
| phi4-14b | 0.5660 | 1.0000 | 0.0852 | 0.0000 |
| qwen2.5-7b-oransight | undefined | 0.0000 | 0.0000 | 0.0000 |
| qwen2.5-7b | 0.2569 | 0.9333 | 0.3000 | 0.0000 |
| qwen3-4b-thinking | undefined | 0.0000 | 0.0000 | 1.0000 |
| qwen3-4b | 0.1000 | 1.0000 | 1.0000 | 0.0000 |
| qwen3-8b | 0.1630 | 1.0000 | 0.5704 | 0.0000 |
| tele-llama3-8b | 0.1000 | 1.0000 | 1.0000 | 0.0000 |

Fault detection means emitting any allowed fault label, even if it is the wrong fault type. Root-cause accuracy, balanced accuracy, macro-F1, kappa, per-class Wilson intervals and 10,000-replicate deterministic class-stratified bootstrap intervals are separately retained in `l1_stress_prevalence_analysis.json`. Precision, recall and false-alarm Wilson intervals appear there and in `l1_stress_prevalence.csv`. These are descriptive comparisons; this supplemental split is not an additional confirmatory Holm family.

Phi-4-14B detected all 30 faults with 23 false alarms among 270 normal cases: recall 1.0000, false-alarm rate 0.0852, precision 0.5660. Only 9/30 faults receive the correct root-cause label (4 coverage, 5 slice imbalance); all 7 congestion and all 8 interference cases are misclassified. Overall five-class accuracy is 256/300 (85.33%), below the 90% all-normal accuracy reference, while balanced accuracy is 0.4222 versus the all-normal 0.20. This illustrates why detection, root-cause accuracy and class-balanced metrics must be reported separately. The evidence concerns this finite synthetic split, with only 30 fault cases; it does not establish frontier performance, correct root-cause identification, deployment reliability, or superiority under main L1/L2 criteria. Llama-3-8B detected 29 faults with 92 false alarms; Qwen-2.5-7B detected 28 with 81 false alarms. Other configurations include both pervasive alarms and near-total missed detection.

Llama-3.1-8B-ORANSight has precision 1.0 because its only two alarms are faults, while its recall is 2/30. A zero false-alarm rate or undefined precision for an all-normal model is not good detection performance. Invalid outputs are abstentions and count as missed faults; the headline false-alarm denominator includes all 270 normal cases. Invalid-normal rates and valid-only false-alarm rates are reported separately, so abstention cannot be silently presented as valid normal prediction. Thinking Qwen produces invalid outputs on all 300 cases under the shared 128-token contract.

The measured fault prevalence is fixed by construction. Precision will change at other prevalences. Neither the 270 normal cases nor the 30 faults represent independent deployments or a human-adjudicated field sample. Prompt/offload/repeated-run controls and the other stress splits remain unfinished.

Reproduce: `.venv/bin/python scripts/phase1_analyze_stress.py --split prevalence`, then `.venv/bin/python scripts/phase1_prevalence_figure.py`. The figure generator requires all 19 models and verifies analysis dataset/source/input hashes before plotting Wilson intervals. The separate `prevalence_figure_manifest.json` binds the rendered artifacts to the analysis.

Deterministic illustrative witnesses and complete error counts for all 19 configurations are in `l1_prevalence_failure_examples.json`. Selection takes the first lexicographic case per error category and gold class; it does not select only favorable examples. Reproduce with `scripts/phase1_failure_examples.py --level 1 --data data/phase1/l1_stress_prevalence.jsonl --results results/phase1/stress_prevalence --out reports/phase1/l1_prevalence_failure_examples.json`.
