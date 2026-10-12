# Codex supplemental evaluation pause checkpoint — 2026-10-12

The user requested a temporary pause. The Codex runner was interrupted and is
no longer active. The full suite has **2,044 of 5,040** planned answers, leaving
2,996. The runner's persistent `HALTED.json` marker prevents accidental resume.

The audit passed for every saved answer: 2,044 unique fresh Codex threads,
unchanged canonical Phase 1 prompts, matching model and harness identity,
validated parser output, successful backend response, empty tool traces, and
no malformed answer rows. `results/phase1/codex_v1/full/audit.json` records
the trace hashes; `summary.json` contains the current partial metrics. These
partial L1 scores are prefix-biased and must not be treated as final results.
The completed L2 outputs are unscored proposals for Mac ns-3 scoring.

Coverage at pause:

| Repeat | Model | L1 | L2 |
|---|---|---:|---:|
| 1 | GPT-6 Astra, low | 535 / 600 | 240 / 240 |
| 1 | GPT-6 Luna, low | 600 / 600 | 240 / 240 |
| 2 | GPT-6 Astra, low | 318 / 600 | 20 / 240 |
| 2 | GPT-6 Luna, low | 91 / 600 | 0 / 240 |
| 3 | GPT-6 Astra, low | 0 / 600 | 0 / 240 |
| 3 | GPT-6 Luna, low | 0 / 600 | 0 / 240 |

To resume deliberately, inspect the existing quota stop records, remove
`results/phase1/codex_v1/full/HALTED.json`, then run:

```sh
/Users/awiskarpokhrel/projects/oran-llm-ran-control/.venv/bin/python scripts/phase1_codex_run.py --out-dir results/phase1/codex_v1/full --streams 4
```
