# L2 control simulator outcomes (60-task subset)

Reference is the same-Mac Metal run. Invalid proposals count as unsuccessful tasks. Paired deltas compare identical tasks; intervals use 10,000 deterministic environment-by-intent stratified bootstrap replicates (seed 1234). Exact McNemar p-values are Holm-adjusted over all 15 model/condition tests. This small control set is not a substitute for the full 240-task primary analysis.

| Condition | Model | Metal success | Control success | Delta (95% paired CI) | Exact McNemar p | Holm p (15) |
|---|---|---:|---:|---:|---:|---:|
| l2_repeat1 | llama3.2-1b | 0/60 | 0/60 | 0.0 pp (0.0, 0.0) | 1 | 1 |
| l2_repeat1 | qwen2.5-7b | 26/60 | 26/60 | 0.0 pp (0.0, 0.0) | 1 | 1 |
| l2_repeat1 | qwen2.5-7b-oransight | 12/60 | 12/60 | 0.0 pp (0.0, 0.0) | 1 | 1 |
| l2_repeat2 | llama3.2-1b | 0/60 | 0/60 | 0.0 pp (0.0, 0.0) | 1 | 1 |
| l2_repeat2 | qwen2.5-7b | 26/60 | 26/60 | 0.0 pp (0.0, 0.0) | 1 | 1 |
| l2_repeat2 | qwen2.5-7b-oransight | 12/60 | 12/60 | 0.0 pp (0.0, 0.0) | 1 | 1 |
| l2_cpu | llama3.2-1b | 0/60 | 0/60 | 0.0 pp (0.0, 0.0) | 1 | 1 |
| l2_cpu | qwen2.5-7b | 26/60 | 27/60 | 1.7 pp (-5.0, 8.3) | 1 | 1 |
| l2_cpu | qwen2.5-7b-oransight | 12/60 | 10/60 | -3.3 pp (-8.3, 0.0) | 0.5 | 1 |
| l2_paraphrase1 | llama3.2-1b | 0/60 | 0/60 | 0.0 pp (0.0, 0.0) | 1 | 1 |
| l2_paraphrase1 | qwen2.5-7b | 26/60 | 21/60 | -8.3 pp (-18.3, 3.3) | 0.2668 | 1 |
| l2_paraphrase1 | qwen2.5-7b-oransight | 12/60 | 15/60 | 5.0 pp (0.0, 10.0) | 0.25 | 1 |
| l2_paraphrase2 | llama3.2-1b | 0/60 | 0/60 | 0.0 pp (0.0, 0.0) | 1 | 1 |
| l2_paraphrase2 | qwen2.5-7b | 26/60 | 20/60 | -10.0 pp (-20.0, 0.0) | 0.146 | 1 |
| l2_paraphrase2 | qwen2.5-7b-oransight | 12/60 | 10/60 | -3.3 pp (-8.3, 0.0) | 0.5 | 1 |
