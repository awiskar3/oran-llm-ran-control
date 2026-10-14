# Claude Code CLI supplemental evaluation

These results are supplemental to the Phase 1 local-model benchmark. They were
returned from the collaborator's `phase1-gpu-results-adhyadesh` branch at
`491268ad` and imported into a separate result namespace. Dataset files,
prompt-set identities, per-row prompts, raw answers, parser outputs, and source
runner identity were validated before import. The L2 proposals were scored with
the pinned Phase 1 ns-3 simulator. See `claude_cli_v1_import.json` at the parent
directory for the import record and source hashes.

| Model | L1 accuracy (n=600) | L2 success (n=240) | L2 mean gain |
|---|---:|---:|---:|
| Claude Opus 4.6 CLI | 87.17% | 58.75% | 0.7232 |
| Claude Sonnet 5.5 CLI | 94.67% | 78.33% | 0.7984 |

The generated L1/L2 tables and uncertainty summaries are in this directory.
L2 success includes invalid answers as unsuccessful; parser-valid counts are
236/240 for Opus and 234/240 for Sonnet. The model intervals are per-model
Wilson intervals; gain intervals use the analysis pipeline's deterministic,
within-stratum bootstrap. These CLI results are not included in the primary
local-model paired-comparison family.

## Protocol limits

The CLI runner used the frozen `gpu-v4` prompt builder and the same versioned
Phase 1 datasets, but it could not enforce the output-token cap, temperature,
or seed. Sonnet L1 had 103 of 600 responses above the nominal cap; Opus had
none. L2 over-cap counts were 19/240 for Sonnet and 76/240 for Opus. All raw
responses are retained. The results must therefore be reported as
API/CLI-supplemental evidence, not as a cap-compliant or hardware-matched
comparison with the local GGUF runs. CLI request latency excludes local L2
simulation time and is not an end-to-end task-latency measurement.

## Reproduction

The importer is `scripts/phase1_import_claude_cli.py`. The canonical input
datasets are `data/phase1/l1_v2.jsonl` and `data/phase1/l2_v2.jsonl`; their
validated hashes and source result hashes are recorded in the import manifest.
L2 success fields in the imported result files were produced by the pinned
Phase 1 simulator and cached under `data/phase1/sim_cache_corrected/`.
Regenerate the tables with:

```sh
.venv/bin/python scripts/phase1_analyze.py \
  --level 1 --data data/phase1/l1_v2.jsonl \
  --results results/phase1/claude_cli_v1/l1 \
  --out reports/phase1/claude_cli_v1

.venv/bin/python scripts/phase1_analyze.py \
  --level 2 --data data/phase1/l2_v2.jsonl \
  --results results/phase1/claude_cli_v1/l2 \
  --out reports/phase1/claude_cli_v1
```
