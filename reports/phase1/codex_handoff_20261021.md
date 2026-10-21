# Codex GPT evaluation handoff — 2026-10-21

## Where the completed work is

The Codex-harness GPT evaluation is maintained on the separate GitHub branch
`gpt-codex-eval`, at commit
`91f2f74918e74c97132cc6016f379668c98eaea0` (`Complete repeat-one Codex
comparison and ns-3 scoring`). It is intentionally not merged into
`phase1-benchmark`; the two branches remain independently reviewable.

Start with these files on `gpt-codex-eval`:

- `reports/phase1/codex_v1/README.md` — protocol, isolation, limitations,
  reproduction and scoring instructions.
- `reports/phase1/codex_v1/progress_20261021.md` — audited scope, counts,
  results and the original run's quota/capacity history.
- `reports/phase1/gpt_evaluation_handoff.md` — handoff and interpretation.
- `results/phase1/codex_v1/full/repeat1_comparison_summary.md` — scoped
  comparison and scored results.
- `results/phase1/codex_v1/full/ns3_scored_repeat1/` — isolated L2 scoring
  outputs and pinned-simulator provenance.

To inspect it locally without changing branches or this checkout:

```sh
git fetch https://github.com/awiskar3/oran-llm-ran-control.git gpt-codex-eval
git worktree add ../oran-llm-gpt-review FETCH_HEAD
```

## Completed comparison and interpretation

The agreed reduced comparison is one complete repeat for each model: 600 L1
cases and 240 L2 tasks for GPT-6 Astra, and the same for GPT-6 Luna (1,680
answer rows total). All rows were audited with no missing, unexpected or
duplicate IDs; L2 proposals were scored in a separate copy using the pinned
Phase 1 ns-3 build, with zero simulator errors.

L1 accuracy was 583/600 (97.17%) for Astra and 461/600 (76.83%) for Luna.
L2 success was 195/240 (81.25%) for Astra and 111/240 (46.25%) for Luna.
Proposal validity is a separate measure: 237/240 for Astra and 217/240 for
Luna. The complete intervals and additional metrics are in the scoped report.

These are **Codex-harness supplemental** results, not uniform API results.
The comparison has one repeat per model, weaker replication than other Phase 1
evaluations, and no estimate of between-repeat variability. Temperature, seed
and enforced output-token caps were unsupported; requested token budgets were
not enforced. Historical repeat-2/3 partials, traces, halt/capacity records and
other results were preserved and excluded from the primary comparison. No
further model requests were needed for this reduced scope.

## Validation and branch boundaries

The completed GPT branch reports passing 6 Codex adapter tests, 68 Phase 1
tests, 16 parser tests, Python compilation and `git diff --check`. Its final
results, summaries and README are pushed on `gpt-codex-eval` at the commit above.
This handoff note is on `phase1-benchmark` at
`5d6524010ba3de278fc13a10b306bdba528f2af2`, directly after
`18f429f28b17291a16479b121e652abbe4921a20`; neither branch was merged into
`main`, and no GPU archive was changed by this GPT handoff.

The current `TODO_PHASE1_GPU.md` on `phase1-benchmark` is dated 2026-10-17 and
still lists GPU model runs as outstanding. The collaborator branch
`phase1-gpu-results-adhyadesh` currently points to
`f53026cfa257a09ca895bd7fd94b961f6d46d768` (2026-10-16). The collaborator has
since said his assigned work is complete and will not be extended, so reconcile
that older task list and branch snapshot against his final completed-work record
before treating the entire Phase 1 GPU scope as closed. This note closes only
the Codex GPT handoff; it does not claim all Phase 1 requirements are complete.
