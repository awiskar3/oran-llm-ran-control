# Codex-harness supplemental results

Full suite complete: False. Halted: True.

Partial L1 metrics cover completed rows only and are not whole-dataset estimates. L2 proposals are unscored.

| Repeat | Level | Model | Completed | L1 accuracy | L1 macro-F1 | Mean seconds |
|---|---|---|---:|---:|---:|---:|
| repeat1 | l1 | codex-gpt-6-astra-low | 542/600 | 0.9686 | 0.9611 | 3.71 |
| repeat1 | l1 | codex-gpt-6-luna-low | 600/600 | 0.7683 | 0.7462 | 2.71 |
| repeat1 | l2 | codex-gpt-6-astra-low | 240/240 | — | — | 7.86 |
| repeat1 | l2 | codex-gpt-6-luna-low | 240/240 | — | — | 3.38 |
| repeat2 | l1 | codex-gpt-6-astra-low | 326/600 | 1.0000 | 0.6000 | 3.63 |
| repeat2 | l1 | codex-gpt-6-luna-low | 97/600 | 1.0000 | 0.2000 | 3.28 |
| repeat2 | l2 | codex-gpt-6-astra-low | 26/240 | — | — | 7.68 |

Temperature, seed and output-token caps are unsupported by this frozen CLI harness. Low reasoning effort is verified in each outgoing request. Exact account model slugs and returned model IDs are saved; immutable service snapshots are not guaranteed. CLI instructions and environment context are disclosed in traces. No API access, monetary cost, local GPU energy, or L2 success is inferred.
