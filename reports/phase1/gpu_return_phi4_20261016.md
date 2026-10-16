# Validated `phi4-14b` L1 GPU return — 2026-10-16

The collaborator's `phase1-gpu-results-adhyadesh` branch advanced to commit
`88e5c1c5c7c22d151aff13fe061653cd106c69c7` with a complete `gpu-v4`
`phi4-14b` L1 bundle. The archive SHA256 is
`5fea197f9ba43806564471d8003e5bb3a3ae837a6cf2578945892bf0ce2917ab`.
Every entry in the bundle's internal SHA256 manifest passed verification. The
untouched archive and file manifest are retained under
`results/phase1/gpu_imports/gpu-v4/transfers/88e5c1c5/`.

The local importer accepted the exact frozen `gpu-v4` handoff manifest and
validated the model artifact, dataset and prompt identities, receipt, hardware
profile, smoke evidence, runtime commands, CUDA offload logs, and all 600
answer records. The result was independently checked alongside every other
available L1 result: **18 files × 600 cases passed** result, answer, and task
protocol validation.

| Measure | Result |
|---|---:|
| Accuracy | 48.33% (Wilson 95% CI 44.36–52.33%) |
| Balanced accuracy | 48.33% (stratified bootstrap 95% CI 45.33–51.33%) |
| Macro-F1 | 0.4341 (95% CI 0.4066–0.4612) |
| Cohen's kappa | 0.3542 |
| Largest predicted-label share | 41.17% |
| Invalid responses | 0% |
| Length-truncated responses | 17.17% |

This is a general-model control, not a domain/base pair. The result is for the
released Q4_K_M artifact (`009aba717c09d4a35890c7d35eb59d54e1dba884c7c526e7197d9c13ab5911d9`),
served on a GTX 1650 with NGL 12, 8192 context, six threads, seed 1234,
temperature 0, and a 128-token cap using llama.cpp commit `7fe450e19`. Its
request timing is descriptive inference latency; it is not end-to-end task
latency and is not directly comparable across serving tiers.

The versioned 18-model tables, paired analysis, strata, uncertainty, and figures
are in `reports/phase1/l1_gpu_returns_20261016_phi4/`. The mixed-tier request
latency figure identifies serving tiers and uses a separate point key. The
preceding 17-model analysis was left intact.

After this return, corrected L1 coverage is **18/19**; only `gemma3-12b` is
missing. L2 remains **12/19**, with seven assigned configurations outstanding.
The L2 six-pair analysis still needs the missing Phi3.5-mini ORANSight result
before its prespecified Holm family can be finalized.
