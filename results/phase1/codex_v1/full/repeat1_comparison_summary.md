# GPT-6 Codex-harness supplemental comparison — repeat 1 only

Scope is deliberately reduced from three repeats per model to one repeat per model because of time/quota constraints. Repeat2/repeat3 partial data remain preserved but are excluded.

Answer rows verified: 1680/1680; missing: 0.
This single-repeat comparison has weaker replication than the other Phase 1 model evaluations and does not estimate between-repeat variability.

| Model | L1 answers | L1 accuracy | L1 macro-F1 | L2 proposals | Parsed valid proposals | L2 simulation scoring |
|---|---:|---:|---:|---:|---:|---|
| gpt-6-astra | 600/600 | 0.9717 | 0.9714 | 240/240 | 237/240 | Pending; proposals are not successes |
| gpt-6-luna | 600/600 | 0.7683 | 0.7462 | 240/240 | 217/240 | Pending; proposals are not successes |

Codex CLI 0.160.1; exact configured IDs gpt-6-astra and gpt-6-luna; low reasoning effort. Temperature, seed, and enforced output-token caps are unsupported. Requested budgets are metadata only. Classification remains Codex-harness supplemental.

L2 consists of configuration proposals. Simulation success/gain, when present, come only from the separate pinned ns-3 scoring copy and are not properties of the proposal file itself.

Reproduce the focused audit/summary with `PYTHONPATH=src <python> scripts/phase1_codex_repeat1_report.py`. The original `summary.md`/`summary.json` remain the historical full-suite partial summary.
