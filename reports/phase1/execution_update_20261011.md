# Phase 1 execution checkpoint — 2026-10-11

In-progress checkpoint; not Phase 1 completion.

- All three L1 CPU controls now complete: 600 answers each.
- Both L1 paraphrase conditions complete for three controls: 360 answers.
- All six L2 control conditions complete for three models: 1080 proposals.
  These are inference outputs; L2 control simulator scoring is still pending.
- Four GPU L2 primary files fully scored and independently validated against
  raw CUDA receipts and pinned Mac simulator identity. No simulation errors.

| Model | Success / 240 | Success rate |
|---|---:|---:|
| Llama3.2-1B | 0 | 0.00% |
| Qwen2.5-7B base | 96 | 40.00% |
| Qwen2.5-7B ORANSight | 49 | 20.42% |
| Gemma2-2B | 62 | 25.83% |

These are individual completed-run rates, not final all-model inference. Paired
statistics and uncertainty will be recomputed with the complete comparison scope.
Llama's zero valid proposals are preserved; no model-specific parsing relaxation.

Four additional full returns (Gemma2 ORANSight, Phi3.5 base, Llama3.1 base/domain)
are downloaded and validated separately. Their scoring is newly started, not yet
claimed complete. Phi3.5 domain has a published partial bundle, not a full run.

A reader/importer race caused the delegated waiting stage to inspect a visible
file before simulator scoring finished. The reader now acquires the importer
result lock before validating. Active writers are pending; corrupt unlocked data
still fails. Regression tests cover both cases. 113 tests and pyflakes pass.
The waiting stage and observer were manually recovered after diagnosis, without
resetting automatic retry budgets or modifying any model answers.

The collaborator's reduced queue still omits some requirements from the full
Phase 1 plan. These remain incomplete. GPT/Codex evaluation belongs to Awiskar's
separate checkout; no completed GPT results have been received in this worktree.
Remaining work includes primary model coverage, control scoring and inference,
isolated efficiency, final statistics/figures/documentation, and human/external
requirements. Historical artifacts remain frozen.
