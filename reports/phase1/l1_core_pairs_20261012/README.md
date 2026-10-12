# Corrected L1: prespecified core-pair analysis

This is a fresh, provenance-bound rerun of the L1 analysis from the corrected
600-item dataset and the currently imported model outputs. All six prespecified
base/domain pairs are complete at 600 paired items each, so the primary six-pair
Holm family is fully represented. It is a complete report for those six primary
contrasts, while the broader 19-configuration model table remains incomplete:
16 configurations are available and three remain outstanding.

The paired outcome is item-level accuracy difference (domain model minus base),
which equals balanced accuracy difference here because the dataset is exactly
balanced across its five labels.
The report includes exact McNemar tests, Holm-adjusted p-values across the full
six-pair family, paired Bayesian credible intervals, deterministic 10,000
replicate stratified bootstrap intervals (seed 1234), discordant counts, and
planning MDE summaries. A non-significant result is not evidence of equivalence.

The current data show two statistically significant negative paired effects:

| Domain model vs base | Balanced-accuracy difference | Holm-adjusted p |
|---|---:|---:|
| `phi3.5-mini-oransight` vs `phi3.5-mini` | -10.0 percentage points | 4.57e-5 |
| `qwen2.5-7b-oransight` vs `qwen2.5-7b` | -12.33 percentage points | 6.95e-9 |

The other four contrasts are not statistically significant under this protocol;
that does not establish equivalence. These findings apply to the six prespecified
pairs on this dataset and do not imply a general causal effect of fine-tuning.

`l1_analysis.json` binds the dataset hash, input result hashes, model identities,
analysis source hashes, bootstrap settings, and Git revision. `l1_pairs.csv`
contains the primary contrasts; the remaining CSV/JSON/Markdown files contain
the available model, stratum, severity, factorial, confusion, and screening
sensitivity summaries. The historical 200-case L1/Claude CLI results are not
included.
