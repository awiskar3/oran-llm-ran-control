# Phase 1 collaborator GPU handoff

## Latest focused release — gpu-v5-1-tele-pid

Use this release only for the remaining Tele-template queue listed in
`reports/phase1/gpu_v5_tele_handoff.md`. It uses verbosity 3 and checks positive
`nvidia-smi` memory against the exact llama-server PID. It does not infer or
report offloaded layer counts. The queue is `tele-llama3-8b` L1 and L2,
`llama3.2-1b-tele` L2, and `gemma2-2b-tele` L2. Run the two-case smoke for each
model first, then the full 600/240-task run with the same release. Use the
artifact hashes, one job at a time, and send back the full raw worker output
with logs and receipts. Import/scoring remains on the Mac. Do not rerun finished
models from gpu-v1/v4. Other unfinished assignments remain on gpu-v4; the
focused v5 release does not replace their valid outputs.

## CUDA recovery update — gpu-v4 for new jobs

Read `reports/phase1/gpu_recovery_20261010.md` first. It contains the exact
agent assignment, diagnosis, preflight/smoke commands and safe resume rules.
**gpu-v4 supersedes gpu-v3 for new unstarted jobs.** Keep the existing gpu-v1
Gemma job in its frozen directory with its reviewed wrapper and NGL 16.
Do not rerun completed answers or move partial runs into a new release.
**GPT/Codex evaluation belongs to Awiskar, in a separate local checkout.**
It is not assigned to the collaborator and is not yet claimed complete.
Do not start duplicate GPT runs. See `reports/phase1/friend_agent_assignment_20261010.md`
for the copy-and-paste collaborator assignment.


## Full project sync checkpoint — 2026-10-10

The full code, validated datasets, completed Mac results and partial-run snapshots
are now available on **`phase1-benchmark`**. See
`reports/phase1/github_sync_checkpoint_20261010.md` before syncing.
This does not replace the immutable GPU worker archives or require restarting runs.

**Latest evidence supersedes older status below:** a gpu-v1 Gemma3-12B run has
started on a GTX 1650 4 GB laptop with 16 layers offloaded. The received 17-row
partial transfer is preserved and reviewed; no completed GPU primary run is claimed.
Continue that exact run and preserve its CUDA-evidence workaround/logs. Do not
start its duplicate from gpu-v4. New unstarted assignments use gpu-v4.
Qwen base CPU is now complete (600/600); Qwen domain CPU remains active on the Mac.

## Current assignment: gpu-v4 for new unstarted jobs; preserve existing gpu-v1 run

At the 2026-10-09 reassignment the queue was believed unstarted. The later
partial-transfer review above supersedes that assumption. Use **gpu-v4 READY**
for new work, while preserving the already running gpu-v1 Gemma job.
The older releases remain byte-for-byte preserved for provenance; do not start
or combine their result folders. If any earlier run actually exists, report it
before starting its duplicate; the Mac will validate it rather than discard it.

This is the current coordination ledger. Preserve `TODO.md`, historical datasets
and Claude results. Do not merge/rebase, overwrite old outputs, or run setup.sh.
The archive contains full validated L1 (600) and L2 (240), exact artifacts and
protocol identities, protected source hashes and safe resume checks.

## Ownership: GPU inference on collaborator, CPU/scoring on Mac

- **Collaborator:** four unfinished primary L1 runs (2,400 answers) and **all 19
  primary L2 configurations ×240 tasks (4,560 proposals)**.
- **Mac:** CPU controls, dataset/provenance checks, all ns-3 scoring, all statistics,
  figures, failure analysis, documentation and final review. Awiskar also owns
  GPT/Codex evaluation in the separate `oran-llm-gpt-evaluation` checkout and
  `gpt-codex-eval` branch; it is not a collaborator task. Bulk L2 primary
  inference is disabled locally by the ownership file.
- **Necessary Mac measurements:** same-host Metal/CPU/prompt controls and isolated
  Metal efficiency remain local, separate from bulk primary inference. For L2,
  a new 60-task Metal reference ×3 controls (180 diagnostic proposals) preserves
  valid same-host comparisons; never call primary CUDA vs Mac a same-host repeat.
- Keep each base/domain primary pair together on the collaborator GPU host.
  CUDA hardware/offload/build evidence is separate from Apple Metal/CPU data.
- No completed GPU primary result is claimed yet. The received partial transfer
  identifies a GTX 1650 with 4 GB VRAM; verify live hardware before new runs.
  Large models may need fixed partial offload. Continue fitting models if another
  requires unavailable memory/artifacts; preserve and report exact failures.

## Already completed: do not repeat

- Corrected L1 dataset: 600 generated/validated cases.
- L2 dataset: **240 generated/validated tasks**, 60 per environment; feasible/noise
  evidence independently recomputed from pinned cache. Interference delay has 17
  tasks and is reported as sparse, not declared infeasible.
- All 19 L0 models, 450 questions each.
- Fifteen main L1 models; only the four named next are missing.
- All 19 models on all three L1 stress sets.
- Both 600-case L1 repeat rounds for all three controls, plus Llama CPU 600.
- Statistical, parser/provenance and dataset infrastructure. Final analyses pending.
- Legacy Claude results remain historical; they are not corrected-dataset runs.

Completed L1 keys: `llama3.2-1b`, `llama3.2-1b-tele`, `gemma2-2b`,
`gemma2-2b-oransight`, `gemma2-2b-tele`, `phi3.5-mini`,
`phi3.5-mini-oransight`, `qwen3-4b`, `qwen3-4b-thinking`, `qwen2.5-7b`,
`qwen2.5-7b-oransight`, `llama3.1-8b`, `llama3.1-8b-oransight`, `qwen3-8b`,
`gemma3-4b`. Do not run these again at L1.

## Exact collaborator queue

**Priority:** after setup, return L2 for `llama3.2-1b`, then the matched
`qwen2.5-7b` / `qwen2.5-7b-oransight` pair first. These unlock Mac controls and
incremental scoring. Then finish remaining core L2 pairs, the four L1 assignments
and remaining primary L2 configurations. The numbered list defines scope, not a mandatory
model order. Maintain complete 600/240 runs and return each completed model.

1. Read gpu-v4 READY, manifest and recovery guide; verify checksums, prepare
   an isolated snapshot, detect actual GPU/VRAM/OS, reuse the verified pinned CUDA
   server where available and obtain exact GGUF bytes. Preserve older active runs.
2. For each unfinished L1 key, run two-case smoke then **all 600 cases**:
   `gemma3-12b`, `phi4-14b`, `tele-llama3-8b`, `llama3-8b`.
3. Run two-case smoke then **all 240 L2 tasks** for each of these 19 keys:

- `llama3.2-1b`
- `llama3.2-1b-tele`
- `gemma2-2b`
- `gemma2-2b-oransight`
- `gemma2-2b-tele`
- `phi3.5-mini`
- `phi3.5-mini-oransight`
- `qwen3-4b`
- `qwen2.5-7b`
- `qwen2.5-7b-oransight`
- `llama3.1-8b`
- `llama3.1-8b-oransight`
- `qwen3-4b-thinking`
- `qwen3-8b`
- `gemma3-4b`
- `gemma3-12b`
- `phi4-14b`
- `tele-llama3-8b`
- `llama3-8b`

4. Return each completed model promptly with raw JSONL, metadata, hardware profile,
   receipt, model-specific logs/runtime evidence and checksums. Use a separate
   results branch. Mac imports and scores proposals; collaborator never supplies
   simulator success/gain scores.
5. Work sequentially on one GPU. Resume same-profile partial runs, skip verified
   completed files; do not rerun a model because the agent/session restarts.
6. No GPT/Codex, L0/stress/generation/simulator/control work is assigned to this primary
   worker. L1 and L2 for a key are distinct tasks, not duplicates.

## Exact Mac queue

1. Qwen base CPU control is complete. Finish Qwen domain CPU 600; preserve current run.
2. Finish L1 paraphrase controls on the frozen 60-case subset (360 answers).
3. Import collaborator outputs incrementally; validate receipt/artifact/dataset/
   source/protocol/hardware identities and preserve original CUDA fields/bytes.
4. Score all 19 L2 proposals on the pinned Mac ns-3 simulator, safely resume
   transient failures, and keep simulation provenance distinct from inference.
5. Run L2 local Metal reference (180) and repeat/CPU/paraphrase controls (900).
   These are intentional diagnostics, not duplicate 240-case primary runs.
6. After competing workers finish, measure isolated CPU/Metal efficiency and
   task latency. Mac Metal measurements are required controls, not bulk inference.
   Keep inference time distinct from task time including fresh simulation.
7. Recompute paired statistics, 10k stratified bootstrap, Holm, Wilson, gain,
   headroom, uncertainty/MDE; regenerate figures, failure analysis and reports.
8. Run final checks and requirement audit; prepare final handoff with limitations,
   local commits and current Git state. Human/external dependencies remain explicit.

Neither host should launch duplicate active workers. Mac primary stages now
wait for verified GPU imports; delegation alone never marks them complete.

## Remaining conditional or human work: not assigned primary runs

- **Cross-host reproducibility:** the plan calls for matched reruns. The new GPU
  host makes this potentially possible, but `gpu-v3` assigns primary inference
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
cd handoff/gpu-v3
sha256sum -c SHA256SUMS
cd ../..
mkdir -p worker/gpu-v3
tar -xzf handoff/gpu-v3/phase1_gpu_snapshot.tar.gz -C worker/gpu-v3
cd worker/gpu-v3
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

From `worker/gpu-v3`:

```bash
.venv/bin/python scripts/phase1_gpu_download.py \
  --models gemma3-12b,phi4-14b,tele-llama3-8b,llama3-8b \
  --model-dir ~/llm/models
```

For L2, run the download command again with all 19 model keys below (comma-separated),
or download pair-by-pair before each run. The thinking key shares Qwen3-4B weights.
Do not redownload existing checksum-matching files.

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
.venv/bin/python scripts/phase1_gpu_worker.py --level 1 --model llama3-8b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99 --smoke
.venv/bin/python scripts/phase1_gpu_worker.py --level 1 --model llama3-8b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99
```

The gpu-v3 worker sets verbosity 4 itself, clears unrecorded server overrides,
and binds hardware, server bytes, thread count, offload count and logging to each
resumable experiment. Keep its `.hardware.json` alongside results.

Repeat sequentially for the other three assigned L1 models. Only one worker may
use the device at a time. Never lower the context (8192), token caps (L1 128,
L2 1024), change prompts/templates/parsers, increase temperature, or change seed
(1234). The worker enforces the frozen primary protocol. Exact reruns safely
resume; a different dataset/model/binary/offload configuration fails rather than
adopting incompatible answers. Do not splice results from different `ngl` profiles.
For an interrupted compatible run, rerun the same command.

Use the same smoke-first process with `--level 2` for every L2 key listed below,
in this same gpu-v3 snapshot. Return **unscored proposals**. Do not install/run
ns-3 on this laptop for primary scoring. Mac scoring records separate provenance.

Example L2 smoke and full run:

```bash
.venv/bin/python scripts/phase1_gpu_worker.py --level 2 --model gemma2-2b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99 --smoke
.venv/bin/python scripts/phase1_gpu_worker.py --level 2 --model gemma2-2b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99
```

Repeat for all 19 L2 keys. Keep base/domain pairs on this same GPU host and use
matching offload settings within each pair when feasible. Any hardware/profile
failure is a documented blocker, never permission to substitute weights or
reduce the dataset. Preserve evidence and continue other fitting models.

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
tar -czf ../../phase1_gpu_results_gpu-v3.tar.gz \
  data/phase1/gpu_handoff_manifest.json results/phase1/gpu_worker/gpu-v3
cd ../..
sha256sum phase1_gpu_results_gpu-v3.tar.gz > phase1_gpu_results_gpu-v3.tar.gz.sha256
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
