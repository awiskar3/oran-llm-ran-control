# Interim Phase 1 L1 analysis — 2026-10-12

This snapshot has 16/19 complete primary model configurations. All six
prespecified base/domain pairs are present, so the paired table includes the
full six-pair Holm family; three non-paired model configurations and final
stress/control synthesis remain outstanding. The detailed table is generated
from the 600-item corrected, balanced L1 dataset with the frozen parser and
prompt protocol. Do not mix these results with the historical 200-case L1
table or Claude CLI runs.

The strongest current pattern is severe majority-class collapse. Several models
predict one label on nearly every item and score at or near the 0.20 balanced
chance level. Phi3.5-mini ORANSight is 10.0% balanced accuracy versus 20.0% for
its base (paired delta -10.0 points; six-pair Holm p=4.57e-5). Qwen2.5-7B
ORANSight is 20.0% versus 32.3% for its base (delta -12.3 points; Holm
p=6.95e-9). The other four paired deltas are small and not statistically
significant under this analysis; that is not evidence of equivalence. The
Qwen2.5-7B base reaches 32.3% but still assigns 67.7% of predictions to its
most common label. Llama3-8B, newly imported from the collaborator, reaches
30.3% with an 86.0% top-label share.

These are actual negative/weak findings, not grounds to alter the benchmark or
drop configurations. Review per-stratum uncertainty, severity, failure
examples, and the planned controls before making broader claims. The remaining
three primary configurations are still needed for the all-model results table.
`l1_analysis.json` binds the exact dataset, result records, identities, source
hashes, bootstrap seed and replicate count. Model-level and paired tables are
in `l1_models.csv` and `l1_pairs.csv`.
