# GPT evaluation handoff

## Completed Codex-harness supplemental comparison (2026-10-21)

The GPT comparison was deliberately reduced from the original three-repeat plan
to one repeat per model because of time and Codex capacity/quota constraints.
The primary comparison is exactly GPT-6 Astra repeat 1 (600 L1 answers + 240 L2
proposals) and GPT-6 Luna repeat 1 (600 + 240), 1,680 rows total. Repeat2/3
partial results and quota/halt artifacts are retained but excluded. This has
weaker replication than the other Phase 1 model evaluations and cannot estimate
between-repeat variability.

The focused, trace-level audit and comparison summary are reproducible with
`PYTHONPATH=src <python> scripts/phase1_codex_repeat1_report.py --ns3-scored-dir results/phase1/codex_v1/full/ns3_scored_repeat1`. Its outputs are
`results/phase1/codex_v1/full/repeat1_comparison_audit.json` and
`repeat1_comparison_summary.{json,md}`. L1 metrics and L2 proposal validity are
reported there. The proposals were scored in an isolated copy using the pinned
Phase 1 ns-3 build. Astra has 195/240 successful simulations (mean gain 0.856);
Luna has 111/240 (mean gain 0.611), with zero simulator errors. Full metrics and
build hashes are in the scoped summary and
`results/phase1/codex_v1/full/ns3_scored_repeat1/ns3_scoring_provenance.json`.
Do not restart the historical three-repeat runner to reproduce this reduced
comparison.

The rest of this handoff is the original API-evaluation plan and is retained for
historical context; it is superseded for the completed Codex comparison above.

GPT models can be added as proprietary controls; Phase 1 section 3.1 explicitly
calls for a flagship and a small/fast tier each from OpenAI, Anthropic and Google.
The central matched domain/base comparison stays unchanged.

The old Claude results cover a historical 200-case L1 and 60-task L2 benchmark.
GPT runs on those exact historical inputs can be useful supplemental results,
but must stay in a new versioned historical-results directory with their own
protocol manifest. They do not complete the corrected Phase 1 requirements, and
running a different CLI does not automatically reproduce Claude's harness.
The existing Claude CLI token-cap/sampling/thinking limitations are documented in
`collaborator_github_review_20261010.md`.

## Preferred work for the agent

Use `scripts/phase1_evaluate.py` and the corrected 600-case L1 and 240-task L2
files. This enforces the shared prompt/parser/token-budget pipeline and binds
resume to the actual provider configuration, dataset and prompt identities.
API inference uses remote servers; it does not use the laptop GPU. It can run
alongside local GPU work in a separate process/output namespace.

1. Obtain an authorized API credential on the executing host and accessible exact
   model IDs. The Mac currently has no OPENAI_API_KEY. Never commit credentials,
   copy them into output manifests, or paste them into shared logs/chat.
2. Copy `configs/phase1_providers.example.yaml` into a new versioned configuration.
   Retain only the intended provider entries; all template null IDs fail validation,
   including unused entries. Set exact accessible model snapshot IDs, a flagship
   and small tier, and consult each model's documentation for temperature and
   reasoning compatibility. Do not guess an ID from a marketing name.
3. Keep normal and reasoning configurations in separate keys and rows. If a model
   does not support temperature 0, record that limitation explicitly, do not claim
   greedy determinism. The adapter omits temperature only when configured to do so.
   Unsupported requested settings fail instead of silently retrying another policy.
4. Smoke-test isolated copies of a few fixed cases before full execution. Document
   smoke membership; never combine smoke answers with a full run. Do not repeatedly
   spend on invalid configuration errors. Freeze configuration before full runs.
5. Run three full repeats in distinct versioned directories for APIs without seeded
   reproducibility. Use the same model configuration and prompts on every repeat.
   Preserve raw output, metadata, usage, returned model ID, finish reason, access date
   and failures. Max completion tokens includes reasoning tokens where the model
   uses them; exhausted/empty answers remain visible under the fixed protocol.
6. Return L2 unscored proposals plus metadata. Mac performs pinned ns-3 scoring.
   Do not fabricate success, gain, monetary cost or local-hardware efficiency.
7. Publish on a separate results branch; preserve historical results and use exact
   dataset/configuration identity to avoid ID-only reuse.

Example full commands after creating a valid configuration and setting credentials:

```bash
# .venv is the existing repository environment; use the documented Python env.
# config must contain only fully specified intended models; credential is in env.
.venv/bin/python scripts/phase1_evaluate.py --level 1 --data data/phase1/l1_v2.jsonl --out-dir results/phase1/api_openai_v1/repeat1/l1 --models api-openai-flagship,api-openai-small --provider-config configs/phase1_openai_v1.yaml
.venv/bin/python scripts/phase1_evaluate.py --level 2 --data data/phase1/l2_v2.jsonl --out-dir results/phase1/api_openai_v1/repeat1/l2 --models api-openai-flagship,api-openai-small --provider-config configs/phase1_openai_v1.yaml
```

Repeat with `repeat2` and `repeat3`; never reuse a previous repeat's output directory.
L0 API coverage can likewise use the preserved Phase 1 L0 input and level 0.
No paid API requests were made while preparing this handoff. API tests are mocked.
Do not extract answers from this assistant conversation and report them as controlled
GPT benchmark results. If only ChatGPT/Codex/another CLI access is available, record
its actual harness/model/control capabilities; call it supplemental unless the exact
frozen protocol can be enforced and validated. Do not claim it is the API adapter.

Official references checked 2026-10-10:
- API authentication: https://developers.openai.com/api/reference/overview
- Text generation and pinned model snapshots: https://developers.openai.com/api/docs/guides/text
- Reasoning token budgets: https://developers.openai.com/api/docs/guides/reasoning
