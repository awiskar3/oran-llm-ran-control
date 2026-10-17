# Phase 1 collaborator GPU handoff

Status checked 2026-10-17 after importing `phi4-14b` L2 from collaborator
commit `f53026cf` (in addition to its L1 return and the Tele returns from
`baa2cc4a`). This is the
live task list for the collaborator. Read it before starting work; older
sections in previous versions of this file are superseded. Keep Claude's
historical 200-case runs, all v1 artifacts, and Awiskar's separate GPT/Codex
checkout out of this run.

## Current completion state

- L0: all 19 models × 450 cases completed.
- Corrected L1: 18/19 primary model configurations are complete on the
  600-case dataset. All six prespecified base/domain pairs are available. The
  only missing primary configuration is `gemma3-12b`.
- Corrected L2: 13/19 primary configurations are complete, imported, and
  simulator-scored on the Mac. The only missing primary configurations are
  `gemma3-4b`, `gemma3-12b`, `phi3.5-mini-oransight`, `qwen3-4b`,
  `qwen3-4b-thinking`, and `qwen3-8b`.
- Tele primary runs are complete and imported: `tele-llama3-8b` L1 and L2,
  `gemma2-2b-tele` L2, and `llama3.2-1b-tele` L2. **Do not rerun or replace
  these.** Their results and GPU evidence are preserved under
  `results/phase1/gpu_imports/gpu-v4/` and summarized in
  `reports/phase1/gpu_returns_20261015.md`.
- `gemma3-4b` has a complete 600/600 L1 result on Apple Metal. A separate old
  120-case GPU partial remains historical and is not used in the primary row.
- `phi4-14b` L1 is now complete and validated (600/600) at NGL 12 on the GTX
  1650 host. Its 48.33% accuracy, 48.33% balanced accuracy, and 0.4341 macro-F1
  are in the versioned analysis `reports/phase1/l1_gpu_returns_20261016_phi4/`.
- `phi4-14b` L2 is now complete and validated (240/240) at NGL 10 on the GTX
  1650 host. It produced 24 successful tasks (10.0%; Wilson 95% CI 6.8–14.4%),
  118 valid proposals, and 122 invalid proposals, with no simulator errors.
  Analysis: `reports/phase1/l2_gpu_returns_20261017_phi4/`; return and score
  provenance: `reports/phase1/gpu_return_phi4_l2_20261017.md`.
- Collaborator-added `phi4-mini` L1/L2 are validated, imported, and L2-scored
  as a separate exploratory unpaired general-model control. They do not count
  toward the frozen 19 primary configurations or any base/domain pair. Do not
  rerun; see `reports/phase1/phi4mini_exploratory_20261017.md`.
- The 18 fixed-60 L2 robustness outputs (six conditions × three models) are
  simulator-scored and validated; do not regenerate them.
- Every model completed all three L1 stress sets. L1 CPU/repeat/paraphrase controls
  and the L2 control inference/scoring work are already present.
- The focused Tele release fixes the verbosity/template issue without changing
  prompts, model artifacts, dataset, decoding or parsing. Its release note is
  `reports/phase1/gpu_v5_2_tele_handoff.md`.

The current requirement ledger is `reports/phase1/requirement_checkpoint.md`.
Interim model analyses are in `reports/phase1/interim_gpu_l1_20261012/` and
`reports/phase1/interim_gpu_l2_20261012/`. These are explicitly partial; the
L2 pair analysis must be regenerated after all primary returns arrive.

## Exact remaining assignments

Use **gpu-v4** only for these remaining non-Tele primary assignments:

- L1: `gemma3-12b` (600 tasks).
- L2: `gemma3-4b`, `gemma3-12b`, `phi3.5-mini-oransight`, `qwen3-4b`,
  `qwen3-4b-thinking`, and `qwen3-8b` (240 tasks each). `phi4-14b` L2 is
  complete; do not rerun it.

An earlier Gemma3-12B L1 partial and Phi3.5-mini-ORANSight L2 partial were
reported. Inspect their exact release, dataset, artifact hash, receipt, server
binary, host profile, and NGL before deciding whether a safe resume is possible.
If identity cannot be proven compatible with gpu-v4, preserve the partial and
run a separate complete gpu-v4 task set. Never splice answers across releases
or hardware profiles. Do not repeat any of the twelve completed L2 runs or the
eighteen complete L1 runs.

### Suggested run order

1. `phi3.5-mini-oransight` L2 first: this completes the one missing member of
   the prespecified six-pair L2 domain/base comparison family.
2. `gemma3-12b` at both levels, if the measured hardware can run them under
   the frozen context and serving requirements.
3. The remaining exploratory L2 controls: `gemma3-4b`, `qwen3-4b`,
   `qwen3-4b-thinking`, and `qwen3-8b`.

This is a scheduling priority only. Keep every assigned configuration and its
full task count; do not substitute or omit a run because it is slow or difficult.

Do not rerun any completed primary. The six missing L2 keys above are the
only L2 assignments remaining. In particular, `llama3-8b` L1 and L2 are
already complete. Return each full model separately as soon as it finishes,
so the Mac can validate and score it while remaining inference continues.

The collaborator's previously reported machine was a GTX 1650 with 4 GB VRAM
and limited free disk. Recheck actual hardware and available space. Large models
may be infeasible there. Record the exact failure and continue fitting models;
do not silently substitute weights, quantization, prompts or a smaller dataset.

## Get and verify the releases

Work in a separate collaborator results checkout/branch based on
`phase1-gpu-handoff`; do not switch or edit the Mac's `phase1-benchmark`
worktree, main, historical branches, or Awiskar's GPT checkout. Preserve any
existing collaborator results branch and commits.

Fetch the handoff branch and verify the Tele release:

```bash
git fetch origin phase1-gpu-handoff
sha256sum -c handoff/gpu-v5-2-tele-pid/SHA256SUMS
mkdir -p worker/gpu-v5-2-tele-pid
tar -xzf handoff/gpu-v5-2-tele-pid/phase1_gpu_snapshot.tar.gz \
  -C worker/gpu-v5-2-tele-pid
cd worker/gpu-v5-2-tele-pid
python3.14 -m venv .venv
.venv/bin/python -m pip install -r configs/phase1_gpu_requirements.txt
.venv/bin/python scripts/phase1_gpu_worker.py --check
.venv/bin/python scripts/phase1_gpu_worker.py --hardware
```

For non-Tele missing tasks, use the immutable gpu-v4 release from the same
handoff branch in a separate `worker/gpu-v4` directory. Check its `SHA256SUMS`,
extract it into that directory, install its pinned requirements, and run its
`phase1_gpu_worker.py --check`. Never copy result files between release
versions.

The snapshots contain no weights or virtual environment. Download only exact
manifest artifacts for assigned models with `scripts/phase1_gpu_download.py`;
verify the file hashes. Build llama.cpp at pinned commit `7fe450e19` with CUDA
support and use its local `llama-server`. Native Windows is unsupported; use
Linux or WSL2. Do not run `setup.sh` blindly. Do not use a remote server,
Ollama, a different quantization, converted weights, or another model.

## Completed Tele assignments — do not rerun

The Tele L1/L2 runs listed above are complete. Their verbosity-3 serving
exception is documented and independently checked with process-specific
`nvidia-smi` VRAM samples. Do not use old custom verbosity patches, add
`--jinja`/template overrides, or replace these imported results. See
`reports/phase1/gpu_returns_20261015.md` for the evidence and limitations.

## Run the gpu-v4 remaining models

Use the exact missing L1/L2 keys above, and the gpu-v4 snapshot's instructions.
For every model/profile, run the two-case smoke first; inspect output, parser
validity, server logs, receipt and hardware profile; then run the complete 600
or 240 cases. Standard gpu-v4 uses verbosity 4 and positive layer-offload log
evidence. Select a fixed positive `--ngl` supported by actual VRAM. `99` asks
for full offload; lower values request partial offload. Keep base/domain pairs
on the same host and use matching NGL where feasible. If an interrupted run is
resumed, preserve its exact release, dataset, artifact bytes, server binary,
NGL, host and profile.

Never reduce the context (8192), token caps (L1 128, L2 1024), change prompts,
templates, parser, seed (1234) or temperature (0). The worker validates these
identities. Invalid model answers are benchmark outcomes; crashes and missing
GPU evidence are operational failures to document and diagnose.

## Return and hand off results

For each completed model, return the untouched worker directory containing the
JSONL, metadata, receipt, hardware profile, runtime JSON, model-specific logs
and the frozen `data/phase1/gpu_handoff_manifest.json`. Include archive SHA256,
model key, task level, NGL, GPU/driver, llama.cpp commit and any failure notes.
Do not edit answers or add L2 success/gain fields. The Mac imports returns,
validates receipts, and scores every L2 proposal on its pinned ns-3 simulator.

Commit results on the collaborator's separate results branch and push that
branch only when ready; never push main, rewrite history, or merge it into the
Mac branch. Send the result branch and commit ID to Awiskar. Incomplete outputs
must be labeled partial, with completed-row count and reason. Do not remove old
returns when sending new ones.

## Mac-owned remaining work

- Import each new GPU result; verify its model/artifact, dataset/protocol identity,
  receipt and hardware evidence; score L2 proposals on the pinned simulator.
- Complete the final L1/L2 six-pair analyses, Holm correction, confidence
  intervals, MDE, uncertainty, figures, failures and full-model tables only after
  their prerequisite outputs are complete.
- Finish isolated efficiency/task-latency work when remaining primary inference
  and postprocessing are no longer competing for the device. Keep inference
  latency separate from end-to-end task latency. Reliable energy and API-cost
  measurements remain unavailable without suitable sensors/credentials.
- Keep the human L0 audit and L1 expert forms blank until actual independent
  human raters complete them. Do not fabricate annotations.
- External telecom transfer, frontier/proprietary models and public licensing
  remain conditional on compatible data, access and rights. Preserve these as
  explicit blockers rather than forcing labels or inventing results.

The existing Claude results are on the frozen 200-case dataset and use a
separate CLI protocol. They are not comparable with corrected L1. GPT/Codex
results are owned by Awiskar in a separate checkout and are not assigned here.
