# Phase 1 collaborator GPU handoff

This is the new Phase 1 work queue. Preserve the existing `TODO.md`, historical
datasets, and Claude results. This handoff is an inference snapshot, not a merge
of `phase1-benchmark` into main. Do not merge, rebase, overwrite old results, or
run `scripts/setup.sh`. Read this entire file before launching inference.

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
.venv/bin/python scripts/phase1_gpu_worker.py --level 1 --model llama3-8b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99 --smoke
.venv/bin/python scripts/phase1_gpu_worker.py --level 1 --model llama3-8b \
  --model-dir ~/llm/models --server ~/phase1-llama-cpp/build/bin/llama-server \
  --ngl 99
```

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

After each full model run, retain its JSONL, `.meta.json`, `.receipt.json`, and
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
