# Interim Phase 1 L2 GPU analysis — 2026-10-12

This directory is an interim snapshot, not the final Phase 1 L2 report. It
contains nine complete primary model runs (9/19); ten assigned configurations
are still absent or incomplete. The three base/domain pairs available here are
Gemma2-2B, Qwen2.5-7B and Llama3.1-8B. Six-pair family inference and final
claims must wait until all six prespecified pairs are complete and reanalyzed.
The `holm_p` values in the generated table adjust the three currently observed
pairs only. They must not be quoted as the final six-pair correction.

Among the individual interim results, Llama3-8B produced 37 successful tasks
out of 240 (15.4%, Wilson 95% CI 11.4%–20.5%). It had 142 valid proposals, 98
invalid proposals and no simulator errors. Success by environment was 22/60
congestion, 8/60 coverage, 7/60 interference, and 0/60 slice imbalance. These
are descriptive single-run results, not a paired fine-tuning effect.

The paired table currently shows lower binary success for the Qwen2.5-7B
ORANSight configuration than its base (delta -19.6 percentage points; observed
paired interval and bootstrap in `l2_pairs.csv`) and for Llama3.1-8B ORANSight
versus base (delta -14.6 points). Those are preliminary comparisons: finish the
remaining GPU configurations, validate all returns, and rerun the standard
analysis over the full six-pair family before drawing conclusions. Preserve
these negative interim findings; do not select or drop models based on outcome.

`l2_analysis.json`, `l2_models.csv`, `l2_pairs.csv`, and `l2_strata.csv` were
generated from `results/phase1/l2_v2` using the repository's fixed 10,000
replicate stratified bootstrap and seed 1234. All nine rows were complete when
analyzed. Llama3-8B was independently checked for result integrity, task
protocol, parser answers and pinned simulator scoring. Its detailed provenance
and per-environment Wilson intervals are in
`../diagnostics/l2_llama3_8b_result_20261012.json`.
