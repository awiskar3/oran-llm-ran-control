# Phase 1 collaborator GPU handoff

Status checked 2026-10-12. This is the live task list for the collaborator. Read it
before starting work; older sections in previous versions of this file are
superseded. Keep the Claude 200-case runs, all v1 artifacts, and Awiskar's
separate GPT/Codex checkout out of this benchmark run.

## Current completion state

- L0: all 19 models × 450 cases completed.
- Corrected L1: 16/19 primary model configurations completed on the 600-case
  dataset. The six prespecified base/domain pairs are all available. Three
  primary configurations remain: `gemma3-12b`, `phi4-14b`, and
  `tele-llama3-8b`.
- Corrected L2: 9/19 primary configurations completed and simulator-scored on
  the Mac. Completed keys are `llama3.2-1b`, `gemma2-2b`,
  `gemma2-2b-oransight`, `phi3.5-mini`, `qwen2.5-7b`,
  `qwen2.5-7b-oransight`, `llama3.1-8b`, `llama3.1-8b-oransight`, and
  `llama3-8b`. Ten remain. The 18 fixed-60 L2 robustness outputs (six conditions ×
  three models) are now simulator-scored and validated; do not regenerate them.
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

Use **gpu-v5.2** only for the Tele template assignments:

- L1: `tele-llama3-8b` (600 tasks).
- L2: `llama3.2-1b-tele`, `gemma2-2b-tele`, and `tele-llama3-8b` (240 tasks each).

Use **gpu-v4** for the remaining non-Tele assignments:

- L1: `gemma3-12b` and `phi4-14b` (600 each). A 17-row Gemma3-12B gpu-v1
  partial was previously returned. If the exact original output still exists,
  inspect its manifest, artifact hash, receipt, hardware profile and NGL before
  resuming that same experiment. If it does not exist or is incompatible, keep
  it recorded as partial and use a separate compatible gpu-v4 run; never splice
  answers across versions or hardware profiles.
- L2: `phi3.5-mini-oransight`, `qwen3-4b`, `qwen3-4b-thinking`, `qwen3-8b`,
  `gemma3-4b`, `gemma3-12b`, and `phi4-14b` (240 each). An 11/240
  Phi3.5-mini-ORANSight partial was previously reported. Resume it only when its
  exact version/profile/artifact matches; otherwise preserve it and run a clean
  compatible full task set.

Do not rerun any completed primary. The nine completed L2 keys are listed
above. In particular, `llama3-8b` L1 and L2 are already complete. Return each full model separately
as soon as it finishes, so the Mac can validate and score it while remaining
inference continues.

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

## Run gpu-v5.2 Tele jobs

Verbosity 3 is required for these Tele runs because verbosity 4 causes their
frozen template startup probe to fail. The release captures the live
`llama-server` PID and requires `nvidia-smi` to report positive device memory
for that exact PID. Receipts identify this as process-memory evidence and do
not claim an offloaded layer count. Do not use the old custom verbosity patch
or add `--jinja`/template overrides.

For `tele-llama3-8b`, use the known compatible `--ngl 18` on the GTX 1650 class
machine. For the smaller Tele variants, first inspect VRAM and use a positive
NGL that passes smoke. Keep the same server, NGL and hardware profile for that
model's smoke and full run. Run one model at a time.

Example commands (adjust only the local model/server paths and the documented
NGL value):

```bash
.venv/bin/python scripts/phase1_gpu_worker.py --level 1 --model tele-llama3-8b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 18 --log-verbosity 3 --smoke
.venv/bin/python scripts/phase1_gpu_worker.py --level 1 --model tele-llama3-8b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 18 --log-verbosity 3

.venv/bin/python scripts/phase1_gpu_worker.py --level 2 --model llama3.2-1b-tele \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99 --log-verbosity 3 --smoke
.venv/bin/python scripts/phase1_gpu_worker.py --level 2 --model llama3.2-1b-tele \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99 --log-verbosity 3
```

Repeat the same smoke-then-full pattern for `gemma2-2b-tele` and
`tele-llama3-8b` L2. If a smoke cannot establish positive process memory, stop
that model and return the logs; it is not a completed GPU run.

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
