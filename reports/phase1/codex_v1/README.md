# Codex-harness supplemental evaluation v1

## Current primary comparison scope

The final GPT comparison requested for this study is **repeat 1 only**: GPT-6
Astra and GPT-6 Luna, 600 L1 cases and 240 L2 tasks each (1,680 rows total).
This is reduced from the historical three-repeat design because of time and
Codex capacity/quota constraints. It has weaker replication than the other
Phase 1 model evaluations and does not measure between-repeat variability.
Repeat2/3 partial rows, traces, quota records, and the persistent halt marker are
preserved and excluded from the primary comparison. Do not run the all-stream
command below for this scoped study.

Use `scripts/phase1_codex_repeat1_report.py` to audit only the primary repeat-1
files and regenerate the focused comparison outputs. L2 rows are proposals;
report simulator success only from the isolated pinned-ns-3 scoring output. The
original three-repeat commands and protocol description below remain historical
reproduction context, not authorization to continue repeats 2/3.

The completed isolated scoring pass used the exact binary and source hashes in
`reports/phase1/simulator_build.json`; it writes to
`results/phase1/codex_v1/full/ns3_scored_repeat1/` and leaves inference JSONL
files untouched. The completed pass used eight parallel workers; worker count
changes throughput only, while each task retains its fixed simulator seed and
configuration. For a fresh reproducible scoring copy (choose a new output
directory that does not already exist), copy only the two repeat-1 L2 JSONL and
`.meta.json` files there, then run:

```sh
PHASE1_SIM=1 \
NS3_DIR=/path/to/verified/phase1/.phase1_runtime/ns-3-dev \
SIM_SOURCE="$PWD/sim/oran-kpm-scenario-v2.cc" \
SIM_CACHE_DIR=/path/to/private/ns3-cache \
.venv/bin/python src/level2_eval.py \
  --data data/phase1/l2_v2.jsonl --out-dir /path/to/new/scoring-copy \
  --models codex-gpt-6-astra-low,codex-gpt-6-luna-low \
  --phase simulate --workers 8

.venv/bin/python scripts/phase1_codex_ns3_provenance.py \
  --out-dir /path/to/new/scoring-copy \
  --binary "$NS3_DIR/build/scratch/ns3.48-oran-kpm-scenario-default" \
  --source sim/oran-kpm-scenario-v2.cc --cache-dir /path/to/private/ns3-cache \
  --workers 8

PYTHONPATH=src .venv/bin/python scripts/phase1_codex_repeat1_report.py \
  --ns3-scored-dir /path/to/new/scoring-copy
```

This independent checkout starts at published `phase1-benchmark` commit
`e982733eb5293ab92becb0fa31ea9048d2c9a966`. Its `gpt-codex-eval` branch is local.
The original Mac checkout, main, historical outputs and GPU archives are untouched.

The exact account model slugs are `gpt-6-astra` (flagship) and `gpt-6-luna`
(small), both at low reasoning effort, with `codex-cli 0.160.1`. The account
catalog is discovery evidence; successful isolated smoke responses verify actual
access and return the same model IDs. No OpenAI API model access is inferred.
These slugs do not guarantee immutable service snapshots.

## Isolation and protocol

Each question runs in a new ephemeral CLI process with a fresh empty working
directory, HOME and CODEX_HOME. Only a private temporary copy of `auth.json`
is carried over; the original auth/config/memory files are never modified.
The subprocess environment uses an explicit allowlist. No repository files,
labels, past answers, skills, MCP definitions, plugins or project instructions
are copied into the subprocess directories. User configuration and exec rules
are ignored, project instruction loading is disabled, and all runtime feature
flags are disabled except suppression of host skill discovery.

The frozen model catalog retains model IDs and built-in instructions while
restricting tool-capability metadata: shell disabled, patch capability null,
experimental tools empty, search unsupported, standard tool mode. Other tools
are disabled by the explicit configuration. The relay refuses to forward any
request with tools, additional user input, a different model, previous response
context, a reasoning effort other than low, or developer text differing from
the model's exact catalog instruction template. Rejected probes demonstrated
that shell disabling alone was insufficient: question tools also required
`tools.experimental_request_user_input.enabled=false`.

The loopback relay forwards only `/responses` to the official HTTPS Codex
backend using the CLI's authenticated request. It saves request bodies and raw
backend SSE responses but never saves headers or credentials. It permits just
one inference request per question and disables transport retries. This is
Codex authentication, not API inference. Empty tool lists plus exact-context
validation prevent model access to repo, memory, tools and web. The CLI's
read-only sandbox by itself is not a read-isolation guarantee; absence of all
model-facing tools is the boundary used here.

The only supplied task text is the unchanged `phase1_evaluate.prompt(item,level,0)`
prompt, delivered through stdin. The CLI still adds its catalog built-in model
instructions and isolated environment context; these are retained in traces.
Therefore results are **Codex-harness supplemental**, not uniform API results.

The pinned schema exposes `model_reasoning_effort`, but no `temperature`, `seed`,
`max_tokens`, `max_output_tokens` or `max_completion_tokens` configuration.
Temperature and seed are unsupported and omitted; the normal Phase 1 budgets
(128 L1, 512 L2) are recorded as requested, **not enforced**. No prompt wrapper
or concision request is added. Three separate repeats are required. Usage and
reasoning-token usage come from CLI/backend events; hidden reasoning is not
claimed to be available. CLI completion events and backend status/incomplete
information are retained, without inventing API finish reasons. Monetary cost
and local GPU/energy efficiency are not estimated.

Resume binds dataset contents, all prompts, parser sources, exact model spec,
CLI binary/version, harness/catalog/schema hashes and evaluator sources before
reading completed IDs. Every answer carries its identity and prompt hash.
Foreign, duplicate, unidentified or incompatible answers are refused. Output
rows are flushed and fsynced individually. Any error stops a stream; a shared
persistent HALTED marker prevents other streams starting subsequent questions.
Requests already in flight can finish and their completed answers are saved.
Quota/auth errors are never silently retried or used as completed answers.

## Validation

Six mock tests cover unchanged prompts, tool/context/model contamination,
content-bound resume, legacy rejection, fresh subprocess isolation, and fatal authentication/quota preservation. Smoke
runs are deliberately separate from repeats and never adopted into full runs.
`frozen_smoke` contains the first two canonical cases of each level for each
model. Earlier `smoke*` and `validated_smoke` directories retain diagnostics of
configuration development; no rejected request was forwarded. Model outputs
are parsed with the existing Phase 1 parsers. L2 always remains unscored.

## Reproduce

Run from this checkout using the existing read-only Python environment:

```sh
PY=/Users/awiskarpokhrel/projects/oran-llm-ran-control/.venv/bin/python
PYTHONPATH=src "$PY" -m unittest discover -s tests -p test_codex_cli.py -v
# New smoke directory, no output reuse across harness edits:
"$PY" scripts/phase1_codex_evaluate.py --level 1 --data data/phase1/l1_v2.jsonl --out-dir results/phase1/codex_v1/new_smoke/l1 --models codex-gpt-6-astra-low,codex-gpt-6-luna-low --smoke 2
"$PY" scripts/phase1_codex_evaluate.py --level 2 --data data/phase1/l2_v2.jsonl --out-dir results/phase1/codex_v1/new_smoke/l2 --models codex-gpt-6-astra-low,codex-gpt-6-luna-low --smoke 2
# All 12 distinct repeat/level/model streams, four simultaneously:
"$PY" scripts/phase1_codex_run.py --out-dir results/phase1/codex_v1/full --streams 4
"$PY" scripts/phase1_codex_summary.py --out-dir results/phase1/codex_v1/full
"$PY" scripts/phase1_codex_audit.py --out-dir results/phase1/codex_v1/full
```

The CLI path and version are frozen in the adapter. Authentication must already
exist at `~/.codex/auth.json`; never copy credentials into this repository.
`commands.json` records the 12 exact per-stream commands. An interrupted run can
resume under the same identity. After an inference error, inspect failures and
the persistent HALTED marker before deliberately clearing it; do not automatically
retry quota/auth errors. If configuration, model, prompts, dataset or parser
changes, use a new versioned directory and run all repeats again.

The Mac should copy L2 proposals into its own new scoring directory and score
with the pinned Phase 1 ns-3 setup. Do not score these proposal files in place:
the Codex outputs and their identities are immutable input artifacts for scoring.

Official configuration reference:
https://learn.chatgpt.com/docs/config-file/config-reference

Pinned schema and implementation consulted:
https://github.com/openai/codex/tree/rust-v0.160.1/codex-rs

`protocol.json`, per-model `.meta.json`, per-answer records, invocation files,
request audits, CLI events and backend SSE constitute the reproducibility record.
