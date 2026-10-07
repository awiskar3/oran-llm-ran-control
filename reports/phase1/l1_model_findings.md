# In-progress corrected L1 model findings

All six core domain/base comparisons have completed the same corrected 600-item dataset. The separate Qwen thinking configuration has also completed; five larger public configurations and robustness controls remain unfinished; Qwen-3-8B has additionally completed all 600 cases. These are full completed runs, not the final all-model Phase 1 conclusion. The table includes the completed Qwen-3-8B public control.

| Configuration | Balanced accuracy | Macro-F1 | Kappa | Dominant label share of all outputs |
|---|---:|---:|---:|---:|
| gemma2-2b-oransight | 0.2000 | 0.0667 | 0.0000 | 1.0000 |
| gemma2-2b-tele | 0.2100 | 0.0859 | 0.0133 | 0.9633 |
| gemma2-2b | 0.2000 | 0.0669 | 0.0000 | 0.9967 |
| llama3.1-8b-oransight | 0.2283 | 0.1143 | 0.0354 | 0.9450 |
| llama3.1-8b | 0.2233 | 0.1192 | 0.0292 | 0.9350 |
| llama3.2-1b-tele | 0.2000 | 0.0667 | 0.0000 | 1.0000 |
| llama3.2-1b | 0.2000 | 0.0680 | 0.0000 | 0.9767 |
| phi3.5-mini-oransight | 0.1000 | 0.0571 | 0.0000 | 0.5000 |
| phi3.5-mini | 0.2000 | 0.0667 | 0.0000 | 1.0000 |
| qwen2.5-7b-oransight | 0.2000 | 0.0667 | 0.0000 | 1.0000 |
| qwen2.5-7b | 0.3233 | 0.2661 | 0.1542 | 0.6767 |
| qwen3-4b-thinking | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| qwen3-4b | 0.2000 | 0.0667 | 0.0000 | 1.0000 |
| qwen3-8b | 0.2800 | 0.1851 | 0.1000 | 0.9183 |

Dominant label share is the largest allowed-label count divided by all answers, including invalid answers; invalid outputs are separately reported. It differs from the largest output-category share when invalid replies dominate.

Qwen-2.5-7B base performs above the balanced 0.20 chance reference but remains well below the fixed KPI tree (0.9883 balanced accuracy). Its ORANSight artifact scores 0.20. Phi ORANSight scores 0.10 versus its base at 0.20; half its responses are invalid. Exact paired accuracy tests, corrected across the six prespecified core comparisons, find negative differences for these two artifact pairs: Qwen −12.33 percentage points, Holm p≈6.95e−9; Phi −10 points, Holm p≈4.57e−5. The other four core pairs are non-significant, not equivalent. Paired credible intervals, discordant counts, planning MDEs, and deterministic class/cell-stratified bootstrap intervals appear in `l1_pairs.csv`. Balanced-accuracy and macro-F1 uncertainty appear in `l1_models.csv`.

Under the shared 128-output-token contract, the thinking configuration produces no valid final labels across 600 cases; this is a budget-constrained result, not an unrestricted reasoning evaluation. Native serving templates are fixed and recorded. The artifact pairs are observational comparisons of available quantized models, not a causal intervention isolating only domain fine-tuning; parent/version/quantization limitations remain documented.

The empirical bootstrap can degenerate for constant class predictions when resampling within fixed gold strata. This reflects conditioning on observed outputs and class proportions, not certainty under new seeds, populations, prompts, or model reruns. Exact McNemar and paired Bayesian intervals remain separately reported; they answer different sampling questions. No alternate scoring is introduced to improve a model's result.

Raw answers, sidecar identities, dataset labels, and extraction were independently checked on all 13 completed core/thinking files and the newly completed Qwen-3-8B file. The full main dataset and the uniform post-hoc symptom-screen-exclusive sensitivity both remain available; the sensitivity never replaces primary gold labels. Local request latency collected during concurrent simulations is descriptive, not isolated task efficiency. Final available-model reports and figures will be regenerated after the remaining experiments.

A subsequent artifact audit found a length-associated invalidity pattern for Phi ORANSight and LongRoPE factors missing from its released GGUF relative to its current upstream configuration. A separately prespecified 60-item configuration sensitivity has completed both variants: declared-attention yields all invalid outputs, while the Phi-formula setting yields zero invalid outputs and chance accuracy. The negative primary result remains an as-released-artifact observation; it must not be interpreted as an isolated causal effect of domain fine-tuning. See `phi_artifact_validity.md`.
