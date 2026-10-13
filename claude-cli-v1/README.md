# Phase 1 Claude CLI answers (claude-cli-v1) — for Awiskar to simulate and evaluate

Requested by the laptop owner on 2026-10-13: Phase 1 L1 (600 cases) and L2 (240 tasks) answers from
**Claude Sonnet 5.5** (`claude-sonnet-5-5`) and **Claude Opus 4.6** (`claude-opus-4-6`).
**Awiskar: please simulate the L2 proposals on the pinned simulator and evaluate L1 and L2** like the other
Phase 1 models. Nothing here is scored; L1 `correct` is only the frozen parser's verdict.

- **Questions:** the canonical `data/phase1/l1_v2.jsonl` / `l2_v2.jsonl` of the verified gpu-v4 snapshot and its
  frozen `phase1_evaluate.prompt(item, level, 0)`, `parse_reply` / `parse_multiple` / `parse_answer` (parser 2).
  Budgets 128 (L1) / 1024 (L2) are recorded but cannot be enforced by the CLI; longer replies are kept whole and
  flagged `finish_reason: over_budget`.
- **Route:** Claude Code CLI on the laptop owner's login (no API key), same isolation as the Claude runs on
  `main` (`ClaudeCLIModel`): one fresh `claude -p` session per question in a new empty temp directory outside any
  repository, empty system prompt, no tools, no skills, no settings sources, no MCP, no session persistence,
  thinking requested off. The model gets **no code or files from this repository**. An isolation probe
  (2026-10-13) confirmed the only extra context is ~600 tokens of generic CLI harness text (environment, date,
  account email); no CLAUDE.md, memory, files or tools.
- **Not controlled, as on main:** temperature (CLI default sampling), seed, max_tokens; these models still spend
  ~500 hidden thinking tokens on L2 despite thinking off (`thinking_tokens` recorded per row). Report these rows
  apart from the local GGUF models (different serving semantics), like the earlier Claude rows.
- **Files:** `l<level>/<model>.jsonl` (one row per question: parsed fields, raw reply, tokens, latency,
  `api_model`, `prompt_sha256`, `identity_sha256`), `<model>.jsonl.meta.json` (identity: dataset hash, prompt hash,
  parser source hashes, CLI version and flags, runner hash). `l*/smoke/` holds the 2-case smoke runs (not results).
  Runner: `diagnostics/phase1_claude_cli_evaluate.py`; queue: `diagnostics/run_claude_cli_phase1.sh`.
- Run as on main: one systemd user unit (`oran-claude-phase1`, Restart=on-failure, RestartSec=10min, sleep
  inhibited), one question at a time. Errors (outage, usage limit) are retried for up to 6 h and never written as
  answers; runs resume from the file.
