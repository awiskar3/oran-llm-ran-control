# Exploratory Phi-4-mini general-model control — 2026-10-17

The collaborator added Phi-4-mini outside the frozen `gpu-v4` primary assignment.
Its receipts extend the in-memory model allow-list for this single model; they
do not modify the frozen handoff snapshot. We accepted these outputs as a
separate exploratory general-model control because the returned bundles bind
to the same corrected L1/L2 datasets and task prompts. Phi-4-mini is an
untuned general model with no O-RAN/telecom fine-tuned counterpart, so it is
excluded from primary model coverage and all paired fine-tuning tests.

Both untouched archives and all internal file hashes passed. The dedicated
`scripts/phase1_gpu_import_phi4mini.py` importer reconstructs and checks the
documented extended model entry, verifies the return receipts, model artifact,
dataset and prompt/parser protocol, native chat template, hardware profile,
smoke/full-run launch records, and positive CUDA evidence. It stores the
outputs under `results/phase1/exploratory/phi4-mini/` and scores L2 using the
pinned simulator. The source bundles remain preserved under
`results/phase1/gpu_imports/gpu-v4-phi4mini/transfers/f53026cf/`.
The corrected cache outputs for both Phi-4 L2 returns are indexed with task IDs
and per-file SHA256 hashes in `reports/phase1/gpu_simulation_cache_manifest_20261017.json`.

| Level | Result | Additional evidence |
|---|---:|---|
| L1 | 118/600 correct (19.7%; Wilson 95% CI 16.7%–23.0%) | Balanced accuracy 19.7%; macro-F1 0.067; 97.5% of predictions are `normal` |
| L2 | 28/240 successful (11.7%; Wilson 95% CI 8.2%–16.3%) | 45 valid and 195 invalid proposals; mean capped metric gain 0.128 (stratified bootstrap 95% interval 0.089–0.168); zero simulator errors |

The L1 model is at the 20% balanced-class chance reference and its dominant
`normal` prediction is not explained by class imbalance. Most L2 proposals
are invalid; the returned failure analysis reports lists where scalar knobs
are required. The L2 success rate is approximately the mean random-candidate
reference (11.9%; empirical headroom -0.003, 95% stratified bootstrap
interval -0.048 to 0.043). This is a single exploratory model run, not
evidence about the causal effect of domain tuning.

**Scoring correction:** the first exploratory import committed in `fac11402`
loaded the host's default ns-3 binary (`ebd6d659…`) before configuring the
Phase 1 runtime. That binary differs from the pinned Phase 1 build
(`f09f6dc3…`). The L1 inference answers were unaffected. We re-scored all 45
valid L2 proposals using the pinned binary and corrected cache namespace;
20 tasks changed from failure to success, one changed from success to failure,
and 41 rows' gain and metric-value scores changed. The earlier L2 score table
is superseded. The importer now configures and verifies the pinned
binary before any validation imports simulator code, and it re-scores existing
rows when the saved simulator identity differs. Only corrected cache outputs
are retained in the current worktree.

Versioned model tables, uncertainty, confusion matrix, strata, and figures are
in `reports/phase1/phi4mini_exploratory_20261017/`. Timing is request latency
only and excludes simulator execution; it must not be read as end-to-end task
latency. Hardware is the collaborator's GTX 1650 host, using the documented
NGL 99 setting, 8192 context, six threads, seed 1234 and temperature 0.

Archive hashes:

- L1: `101d1d513a64b290b3143fc1c1b07c14169ed6899b5e2c9353ef46ad0dc6e397`
- L2: `a05d243535a201f55c9e46586fa3239b97c76e4592c403b941434b202803cd9a`

Reproduce the import and analysis from the preserved archives with:

```bash
mkdir -p /tmp/phi4mini/l1 /tmp/phi4mini/l2
tar -xzf results/phase1/gpu_imports/gpu-v4-phi4mini/transfers/f53026cf/phi4-mini_l1_ngl99.tar.gz -C /tmp/phi4mini/l1
tar -xzf results/phase1/gpu_imports/gpu-v4-phi4mini/transfers/f53026cf/phi4-mini_l2_ngl99.tar.gz -C /tmp/phi4mini/l2
.venv/bin/python scripts/phase1_gpu_import_phi4mini.py --transfer-root /tmp/phi4mini/l1 --level 1 --archive-sha256 101d1d513a64b290b3143fc1c1b07c14169ed6899b5e2c9353ef46ad0dc6e397
.venv/bin/python scripts/phase1_gpu_import_phi4mini.py --transfer-root /tmp/phi4mini/l2 --level 2 --archive-sha256 a05d243535a201f55c9e46586fa3239b97c76e4592c403b941434b202803cd9a
.venv/bin/python scripts/phase1_analyze.py --level 1 --data data/phase1/l1_v2.jsonl --results results/phase1/exploratory/phi4-mini/l1 --out reports/phase1/phi4mini_exploratory_20261017
.venv/bin/python scripts/phase1_analyze.py --level 2 --data data/phase1/l2_v2.jsonl --results results/phase1/exploratory/phi4-mini/l2 --out reports/phase1/phi4mini_exploratory_20261017
.venv/bin/python scripts/phase1_figures.py --reports-root reports/phase1/phi4mini_exploratory_20261017
```

The importer checks outer and internal archive hashes, the custom receipt and
model identity, the frozen datasets, server launch/hardware evidence, the
recorded simulator build/source hashes, and existing imported rows on resume.
It will not place these outputs in primary result directories.

The model artifact is the pinned `bartowski/microsoft_Phi-4-mini-instruct-GGUF`
Q4_K_M file at revision `7ff82c2aaa4dde30121698a973765f39be5288c0`, SHA256
`01999f17c39cc3074afae5e9c539bc82d45f2dd7faa3917c66cbef76fce8c0c2`.
