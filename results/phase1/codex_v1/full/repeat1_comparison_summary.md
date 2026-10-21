# GPT-6 Codex-harness supplemental comparison — repeat 1 only

Scope is deliberately reduced from three repeats per model to one repeat per model because of time/quota constraints. Repeat2/repeat3 partial data remain preserved but are excluded.

Answer rows verified: 1680/1680; missing: 0.
This single-repeat comparison has weaker replication than the other Phase 1 model evaluations and does not estimate between-repeat variability.

| Model | L1 answers | L1 accuracy | L1 macro-F1 | L2 proposals | Parsed valid proposals | L2 simulation scoring |
|---|---:|---:|---:|---:|---:|---|
| gpt-6-astra | 600/600 | 0.9717 | 0.9714 | 240/240 | 237/240 | 195/240 (0.812, 95% Wilson [0.758, 0.857]); gain 0.856 |
| gpt-6-luna | 600/600 | 0.7683 | 0.7462 | 240/240 | 217/240 | 111/240 (0.463, 95% Wilson [0.401, 0.526]); gain 0.611 |

Codex CLI 0.160.1; exact configured IDs gpt-6-astra and gpt-6-luna; low reasoning effort. Temperature, seed, and enforced output-token caps are unsupported. Requested budgets are metadata only. Classification remains Codex-harness supplemental.

L2 consists of configuration proposals. Simulation success/gain, when present, come only from the separate pinned ns-3 scoring copy and are not properties of the proposal file itself.
Pinned ns-3 binary SHA-256: `f09f6dc30ff3b0b6488363eb27c7ccbeadb33e591bffdc68b597152d77a57dd6`; source SHA-256: `321469e4a428fd32a14600cd00819aee43856926c0a918739ad0f62cc7568773`. Provenance: `results/phase1/codex_v1/full/ns3_scored_repeat1/ns3_scoring_provenance.json`.

Reproduce the focused audit/summary with `PYTHONPATH=src <python> scripts/phase1_codex_repeat1_report.py --ns3-scored-dir results/phase1/codex_v1/full/ns3_scored_repeat1`. The original `summary.md`/`summary.json` remain the historical full-suite partial summary.
