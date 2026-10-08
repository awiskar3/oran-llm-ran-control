# Phase 1 collaborator GPU handoff

This is the new Phase 1 work queue. Preserve the existing `TODO.md`, historical
datasets, and Claude results. This handoff is an inference snapshot, not a merge
of `phase1-benchmark` into main. Do not merge, rebase, overwrite old results, or
run `scripts/setup.sh`. Read this entire file before launching inference.

## Latest release: gpu-v2 L2 is READY

For the seven assigned L2 models, verify `handoff/gpu-v2/SHA256SUMS`,
extract `handoff/gpu-v2/phase1_gpu_snapshot.tar.gz` into `worker/gpu-v2`,
prepare its environment, and follow `handoff/gpu-v2/READY.md`. Run
`phase1_gpu_worker.py --level 2` with the model/server/offload arguments
documented below. Use gpu-v2 only for L2. Continue any unfinished four
L1 assignments in the immutable gpu-v1 snapshot; do not rerun them in gpu-v2.

Earlier counts below are dated checkpoints; this release supersedes the
L2 waiting condition and the 212/240 generation count, not the completed-work exclusions.

## Ownership and start conditions

- Mac: all dataset generation, all ns-3 scoring, statistical analysis, reports,
  same-host repeat/prompt/CPU controls, and the other primary model runs.
- NVIDIA collaborator: remaining L1 primary runs for `gemma3-12b`, `phi4-14b`,
  `tele-llama3-8b`, `llama3-8b`, on the **new frozen 600-case L1 dataset**.
- NVIDIA collaborator after the full L2 release: primary L2 inference for
  `gemma2-2b`, `gemma2-2b-oransight`, `gemma2-2b-tele`, `phi3.5-mini`,
  `phi3.5-mini-oransight`, `qwen3-4b`, `qwen3-4b-thinking` on **all 240 L2 tasks**.
- Those groups preserve base/domain comparisons on one host. CUDA inference is
  recorded separately from Apple Metal and CPU. It is not a new efficiency tier
  measurement or end-to-end task latency experiment.
- Version `gpu-v1` contains complete L1. L2 is deliberately absent while its
  generation is unfinished. A worker rejects L2 until a later immutable snapshot
  explicitly includes the full validated 240 tasks. Never run a partial L2 prefix.
- Follow the release `READY.md` in `handoff/<version>/`: it records validation and
  whether the Mac has delegated ownership. A draft package without that release
  file permits preparation and smoke tests only, not full assigned runs.

## Completed work: do not repeat it

Checkpoint: 2026-10-08. Counts below are progress evidence, not permission to
adopt unrelated answer files. Validate the sidecar/dataset/artifact identity
before resuming any run. The outer repository TODO is the current coordination
ledger; the TODO inside `gpu-v1` is frozen with its snapshot and retains the
original setup/run instructions. Do not edit that frozen inner copy.

| Work | Completed | Owner / instruction |
|---|---|---|
| Corrected primary L1 dataset | 600 cases, generated and validated | Reuse unchanged; neither machine regenerates it |
| L0 primary evaluations | 19 configurations, 450 questions each | Mac done; collaborator does not repeat |
| L1 primary evaluations | 15 configurations, 600 cases each | Mac done; collaborator runs only the four missing keys below |
| L1 prevalence stress | 19 configurations, 300 cases each | Done; collaborator does not repeat |
| L1 borderline stress | 19 configurations, 96 cases each | Done; collaborator does not repeat |
| L1 combined stress | 19 configurations, 60 cases each | Done; fixed-pair limitation documented; do not repeat |
| L1 same-host repeat 1 and repeat 2 | Three control models, 600 cases each in both repeats | Done; Mac resumes past them rather than regenerating answers |
| L1 CPU control: llama3.2-1b | 600 cases | Done; Mac resumes past it |
| Statistics, parser/provenance, generation infrastructure | Implemented and tested | Reuse; final result-dependent analysis still pending |
| Historical 200-case Claude evaluations | Existing historical evidence | Preserve; not a completed evaluation on the new 600 cases |

Completed L1 primary keys are `llama3.2-1b`, `llama3.2-1b-tele`, `gemma2-2b`,
`gemma2-2b-oransight`, `gemma2-2b-tele`, `phi3.5-mini`,
`phi3.5-mini-oransight`, `qwen3-4b`, `qwen3-4b-thinking`, `qwen2.5-7b`,
`qwen2.5-7b-oransight`, `llama3.1-8b`, `llama3.1-8b-oransight`, `qwen3-8b`,
`gemma3-4b`. None is assigned to the collaborator for primary L1.

## Exact remaining queue on the collaborator laptop

1. Detect actual NVIDIA GPU/VRAM/OS, prepare Linux/WSL2 and the pinned CUDA
   server, and obtain checksum-matching artifacts. Reuse existing matching
   weights/builds where possible; setup on this new host is necessary.
2. Shortest/longest two-case smoke per configuration, then full **600-case L1**
   for `gemma3-12b`, `phi4-14b`, `tele-llama3-8b`, `llama3-8b`: four unfinished
   primary runs, 2,400 final answers total. Smoke outputs are separate diagnostics.
3. Commit/return each completed model immediately with its sidecar, receipt,
   logs, hardware/build record and checksums. Resume compatible partial runs;
   never rerun a complete verified file just because the agent restarts.
4. **WAIT for a new full L2 READY release.** Then run **240-case L2** inference
   for `gemma2-2b`, `gemma2-2b-oransight`, `gemma2-2b-tele`, `phi3.5-mini`,
   `phi3.5-mini-oransight`, `qwen3-4b`, `qwen3-4b-thinking`: seven runs, 1,680
   final proposals total. Return unscored proposals. This version has no L2 data.
5. No L0, stress-split, dataset generation, simulator scoring, or Mac repeat/CPU
   control work is assigned to this laptop in the released manifest.

## Exact remaining queue on the Mac

1. Finish L2 generation from its compatible checkpoint to **240 tasks**. At
   this checkpoint 212 exist, so 28 remain; the live count can advance. Validate
   feasibility, strata, candidate/noise evidence and simulator provenance, then
   publish a new immutable complete L2 handoff. Never replace `gpu-v1`.
2. Finish the in-progress **L1 CPU** control for `qwen2.5-7b` (146/600 at this
   checkpoint), then run `qwen2.5-7b-oransight` (600). Keep these on the Mac so
   CPU versus Metal comparisons share the same host. The completed Llama CPU
   run and both completed repeat rounds are safely resumed/skipped.
3. Run two L1 prompt paraphrases on the frozen 60-case subset for each of the
   three controls (`llama3.2-1b`, `qwen2.5-7b`, `qwen2.5-7b-oransight`): 360
   additional control answers. Compute parsed/raw flip rates and uncertainty.
4. Run full **240-case L2** primary inference for the other twelve keys:
   `llama3.2-1b`, `llama3.2-1b-tele`, `qwen2.5-7b`, `qwen2.5-7b-oransight`,
   `llama3.1-8b`, `llama3.1-8b-oransight`, `qwen3-8b`, `gemma3-4b`,
   `gemma3-12b`, `phi4-14b`, `tele-llama3-8b`, `llama3-8b`: 2,880 proposals.
   L1 and L2 are different tasks; a key appearing in both queues is not a
   duplicate experiment. The Mac driver excludes the seven delegated L2 keys.
5. Import all collaborator outputs with receipt/hash/protocol validation;
   preserve their CUDA raw bytes and inference provenance. Score all nineteen
   configurations' L2 proposals with the pinned Mac simulator, recover transient
   failures safely, and retain simulation provenance separately from CUDA.
6. Run L2 control repeats, CPU/offload control, and two paraphrases on the
   fixed 60-task subset for the same three controls: 900 control answers total.
   These test reproducibility; they do not replace primary 240-task results.
7. After competing inference/simulation workers finish, run isolated CPU and
   Metal efficiency measurements: fixed-prompt TTFT/decode/RAM and observed
   task latency/output-token measurements at each level. Keep inference-only
   time distinct from end-to-end L2 time including fresh simulation. Do not
   invent energy, VRAM or API costs when measurement is unavailable.
8. Recompute final L1/L2 success/accuracy/gain and headroom references, paired
   differences/intervals, exact McNemar/Holm, deterministic 10k stratified
   bootstrap, per-stratum uncertainty and MDE; regenerate tables, figures,
   failure examples, sensitivity analyses, datasheets and reproducibility docs.
9. Run final tests/static checks, inspect figures and evidence, audit every
   authoritative-plan requirement, record local commits/Git state and produce
   the final Phase 1 handoff. Preserve all historical artifacts.

The Mac queue remains active independently of the collaborator. Neither agent
should launch a second local supervisor or duplicate an active worker. Stage
completion waits for validated imported GPU outputs rather than marking them
complete at delegation time.

## Remaining conditional or human work: not assigned primary runs

- **Cross-host reproducibility:** the plan calls for matched reruns. The new GPU
  host makes this potentially possible, but `gpu-v1` assigns primary inference
  only. GPU hardware/build must first be established. The owner will release
  a separate matched-data control protocol/manifest before these deliberate
  additional experiments; the collaborator must not improvise them or reuse
  primary files as controls. CPU/Metal controls alone do not satisfy this item.
- **Optional Q8/FP16 and CUDA efficiency/energy controls:** depend on actual VRAM,
  available artifacts and reliable sensors. Require a separate reviewed release;
  do not change the current Q4 primary weights or call request latency energy.
- **Additional vendor/frontier models:** unavailable API/artifact access remains
  an external dependency. Old Claude CLI runs do not satisfy the new protocol.
  New controlled runs need their own pinned provider configuration and dataset
  identity, identical budgets/rules, and recorded cost/latency semantics.
- **Human annotation:** independent raters must complete the prepared L0 audit
  and L1 expert-review forms. Neither agent may fill them as human judgments.
- **External transfer/realism:** the compatible labeled source, access and rights
  still need resolution; adapter/specification work exists. Do not force an
  incompatible taxonomy or fabricate a 50-case transfer result.
- **Release rights and paper review:** authors must review licensing/redistribution,
  scientific claims, limitations and venue submission. The private handoff push
  is not permission to make data public, merge main, or submit a paper.

The full Phase 1 requirement inventory is maintained on the Mac. This ledger
makes conditional work visible; it does not declare it finished or assign tasks
that the current worker manifest cannot execute.

## 1. Prepare an isolated checkout and snapshot

Fetch `phase1-gpu-handoff` from the project repository. Create your own working
branch, for example `phase1-gpu-results-<your-name>`, from that branch. Keep main
and the historical branches untouched. The originating Mac stays on
`phase1-benchmark`; do not change its worktree.

From the checkout root, select the newest released version:

```bash
cd handoff/gpu-v1
sha256sum -c SHA256SUMS
cd ../..
mkdir -p worker/gpu-v1
tar -xzf handoff/gpu-v1/phase1_gpu_snapshot.tar.gz -C worker/gpu-v1
cd worker/gpu-v1
python3.14 -m venv .venv
.venv/bin/python -m pip install -r configs/phase1_gpu_requirements.txt
.venv/bin/python scripts/phase1_gpu_worker.py --check
```

Use Python 3.14 if possible. If exact dependency wheels are unavailable, report
the precise platform/interpreter/package failure rather than silently changing
versions. Native Windows is unsupported because locks require `fcntl`: use
Linux or WSL2 with NVIDIA CUDA support. The snapshot intentionally contains no
GGUF weights, simulator build, or copied virtual environment. Do not edit its
protected files; manifest verification fails on drift. An outer Git checkout
provides the execution commit; the manifest separately records the original
source commit and all frozen source hashes.

## 2. Detect hardware and build the pinned CUDA server

```bash
nvidia-smi
.venv/bin/python scripts/phase1_gpu_worker.py --hardware
```

Record GPU model, VRAM, driver, RAM, operating system, CUDA toolkit and compiler.
Install the official CUDA toolkit/build prerequisites appropriate to your OS;
verify `nvcc --version`. Do not assume that an NVIDIA laptop has enough VRAM.
12B/14B Q4 weights exceed common 4 GB GPUs. Partial GPU offload is allowed and
must be recorded as such; performance is hardware dependent.

Build upstream llama.cpp **commit prefix `7fe450e19`**, matching the Mac source
version, with CUDA enabled in a new directory outside the frozen snapshot:

```bash
git clone https://github.com/ggml-org/llama.cpp.git ~/phase1-llama-cpp
git -C ~/phase1-llama-cpp checkout --detach 7fe450e19
cmake -S ~/phase1-llama-cpp -B ~/phase1-llama-cpp/build \
  -DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release
cmake --build ~/phase1-llama-cpp/build --target llama-server -j 4
~/phase1-llama-cpp/build/bin/llama-server --version
```

The worker rejects another source version or missing positive CUDA offload logs.
A CUDA binary hash naturally differs from the Metal binary: both source version
and actual binary hash are recorded. Do not use Ollama, vLLM, a remote server,
different quantization, or a different model just to make the run fit.

## 3. Obtain exactly the assigned artifacts

From `worker/gpu-v1`:

```bash
.venv/bin/python scripts/phase1_gpu_download.py \
  --models gemma3-12b,phi4-14b,tele-llama3-8b,llama3-8b \
  --model-dir ~/llm/models
```

All model filenames, repositories, exact artifact SHA256, template overrides,
and known upstream revisions are in the manifest. Accept the applicable model
licenses normally. If a gated source requires account access, report that
dependency. Existing files are verified, never overwritten. For older artifacts
without a recorded upstream revision, a current download is accepted only if its
bytes match the frozen artifact hash; otherwise obtain the exact artifact from
the owner or locate its matching revision. Never substitute an updated GGUF.
`qwen3-4b-thinking` reuses the exact Qwen3-4B weight file with its registered
thinking configuration. Do not convert or requantize any weights.

## 4. Run smoke checks, then all assigned cases

Start with one model and the largest feasible **fixed** positive offload count.
`99` requests full offload. If VRAM is insufficient, choose a smaller value (for
example `16`) and repeat the smoke in that distinct `ngl16` output directory.
The smoke contains the shortest and longest prompts, not the full experiment.
Inspect both completed raw answers, logs, receipt and errors before the full run.
Invalid model answers can be genuine outcomes; a server crash is not an outcome.

```bash
# Required for the immutable gpu-v1 worker: expose actual CUDA/offload evidence.
export LLAMA_ARG_LOG_VERBOSITY=4
.venv/bin/python scripts/phase1_gpu_worker.py --level 1 --model llama3-8b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99 --smoke
.venv/bin/python scripts/phase1_gpu_worker.py --level 1 --model llama3-8b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99
```

The pinned llama.cpp build defaults to verbosity 3, which suppresses library
INFO messages containing the CUDA backend and offloaded-layer evidence. Set the
export above in the same terminal before **every gpu-v1 smoke/full session**.
Verbosity 4 changes diagnostic logging only; prompts and decoding remain frozen.
The upcoming gpu-v2 worker sets and records this value itself.

If a gpu-v1 smoke already finished inference but failed with missing CUDA log
evidence at verbosity 3, preserve its whole `smoke` directory by moving it to a
new, unused diagnostic name such as `smoke_before_logging_fix`. Then set the
export and repeat only the two-case smoke. Merely resuming those completed rows
will not start a server and cannot regenerate the missing startup evidence.
Do not remove primary results or fabricate backend proof. If any full run was
already started without this prerequisite, preserve it and return its logs for
review before continuing; do not silently certify it as a verified CUDA run.

Repeat sequentially for the other three assigned L1 models. Only one worker may
use the device at a time. Never lower the context (8192), token caps (L1 128,
L2 1024), change prompts/templates/parsers, increase temperature, or change seed
(1234). The worker enforces the frozen primary protocol. Exact reruns safely
resume; a different dataset/model/binary/offload configuration fails rather than
adopting incompatible answers. Do not splice results from different `ngl` profiles.
For an interrupted compatible run, rerun the same command.

After a later READY L2 snapshot, create a separate `worker/<new-version>` folder,
verify its checksums, install its environment, and run all seven assigned keys
with `--level 2`. Never copy L1 or historical answer files into it. Use the same
smoke-first process and return **unscored proposals**. Do not install/run ns-3 on
this laptop for these primary scores. Mac scoring adds a separate provenance
receipt without relabeling CUDA inference as Mac inference.

## 5. Return completed results promptly

After each full model run, retain its JSONL, `.meta.json`, `.receipt.json`,
any `.hardware.json` profile produced by that release, and
all model-specific server logs plus `runtime.json`. Include the frozen handoff
manifest, hardware/build records, actual commands, and any errors. Do not commit
GGUFs, environment directories, downloaded credentials or tokens.

The receipt binds the dataset, result file, sidecar, CUDA evidence and handoff.
Return the original bytes. Do not edit answers or scores after reading labels.
L1 invalid replies remain incorrect; L2 invalid proposals remain invalid. Preserve
failed attempts in a separate diagnostic directory and document their cause.

From the snapshot root, collect results into an archive (replace the run profile
if it is not `ngl99`):

```bash
tar -czf ../../phase1_gpu_results_gpu-v1.tar.gz \
  data/phase1/gpu_handoff_manifest.json results/phase1/gpu_worker/gpu-v1
cd ../..
sha256sum phase1_gpu_results_gpu-v1.tar.gz > phase1_gpu_results_gpu-v1.tar.gz.sha256
```

Commit the result archive/checksum and a short progress note on your own results
branch after each complete model; push that branch if the repository owner has
authorized it. Do not push main or merge another person's branch. Share the branch
and commit identifiers with the owner. Incomplete runs may be backed up separately
but must not be reported as completed evaluations. The Mac will verify receipts,
import to versioned paths, score L2 on its pinned simulator, then recompute paired
statistics and figures. Model accuracy from the old 200-case Claude runs must
remain clearly separate from the new 600-case benchmark.

## Agent completion checklist

- Check released READY status, assignment, frozen dataset count/hash and sources.
- Record hardware, CUDA/toolchain, source commit, binary hash, model bytes.
- Complete two-case smoke per model/config before its full run.
- Complete every assigned full run; verify expected 600 or 240 unique IDs.
- Preserve raw replies, sidecars, receipts, runtime/server logs and failure evidence.
- Return incremental completed results on a separate results branch, with hashes.
- Report inaccessible artifacts, VRAM/build failures, and incomplete runs honestly.
- Leave generation, simulator scoring and final statistics to the Mac owner.
- Do not announce Phase 1 complete: human audits and other tracked dependencies
  remain separate requirements in the authoritative benchmark plan.
