# Codex-harness supplemental results

Full suite complete: False. Halted: True.

Partial L1 metrics cover completed rows only and are not whole-dataset estimates. L2 proposals are unscored.

| Repeat | Level | Model | Completed | L1 accuracy | L1 macro-F1 | Mean seconds |
|---|---|---|---:|---:|---:|---:|
| repeat1 | l1 | codex-gpt-6-astra-low | 466/600 | 0.9678 | 0.7839 | 3.62 |
| repeat1 | l1 | codex-gpt-6-luna-low | 600/600 | 0.7683 | 0.7462 | 2.71 |
| repeat1 | l2 | codex-gpt-6-astra-low | 224/240 | — | — | 7.82 |
| repeat1 | l2 | codex-gpt-6-luna-low | 240/240 | — | — | 3.38 |
| repeat2 | l1 | codex-gpt-6-astra-low | 248/600 | 1.0000 | 0.6000 | 3.48 |
| repeat2 | l1 | codex-gpt-6-luna-low | 5/600 | 1.0000 | 0.2000 | 2.68 |

Temperature, seed and output-token caps are unsupported by this frozen CLI harness. Low reasoning effort is verified in each outgoing request. Exact account model slugs and returned model IDs are saved; immutable service snapshots are not guaranteed. CLI instructions and environment context are disclosed in traces. No API access, monetary cost, local GPU energy, or L2 success is inferred.
