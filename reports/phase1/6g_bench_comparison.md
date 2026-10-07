# Related-work positioning: 6G-Bench and the Phase 1 benchmark

6G-Bench overlaps substantially with our research area. Its inspected evaluation selects an MCQ action from a task-conditioned semantic episode; our L2 proposes numeric configuration values and scores a simulator re-run. This difference concerns the evaluation interface and evidence, not a ranking of benchmark quality.

| Aspect | 6G-Bench, inspected arXiv v1 | Our Phase 1 scope |
|---|---|---|
| Evaluation interface | Task-conditioned MCQ action selection | L0 MCQ; L1 telemetry labels; L2 configuration JSON and simulator scoring |
| Control evidence | Correct option against a predefined answer | Intent achievement and protected-metric harm after ns-3/5G-LENA re-simulation |
| Temporal framing | Reasoning over semantic episode context | Static L1 snapshots and one-step L2 intervention evaluation |
| Central comparison | Broad foundation-model evaluation | Six paired published domain/general artifacts, with additional controls |
| Validity | Reports expert validation | Leakage/traffic checks executed; human L0 and independent causal review pending |

Source: [6G-Bench methods](https://arxiv.org/html/2602.08675v1), especially III-A6 and III-C. Source retrieval and version records are in `external_source/6g_bench_comparison_sources.json`. We inspected the preprint methods and verified journal-publication metadata separately; the final journal text was not fully inspected.

The [small-model follow-up](https://arxiv.org/abs/2603.02156v2) also overlaps with edge-efficiency research. Our paper must therefore avoid broad claims that prior telecom benchmarks only test knowledge, or that small-model/edge measurements alone establish novelty. A narrower contribution combines controlled telemetry, executed configuration consequences, paired artifact comparisons, uncertainty, resume safety and reproducible failure analysis. A complete search of related simulation/control benchmarks and final L2 findings are still needed before any priority claim.

The benchmarks' scores cannot be compared directly: task populations, action interfaces, prompts, token budgets and model artifacts differ. A 6G-Bench MCQ cannot be relabeled as one of our five root causes without independent compatible evidence; it does not resolve the pending external L1 transfer requirement. No cross-benchmark run, human validation, or superiority claim is inferred from this literature comparison. Current primary experiments remain frozen and continue independently.
