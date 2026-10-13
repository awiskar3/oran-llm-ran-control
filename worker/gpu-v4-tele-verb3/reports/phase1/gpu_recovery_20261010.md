# GPU recovery instructions — 2026-10-10

## Paste this assignment into the collaborator agent

Inspect the existing GPU jobs and outputs before starting anything. Do not delete,
replace, merge, or migrate an existing run just to update the worker. Preserve every
completed answer, frozen dataset/artifact/source hash, runtime log and launch script.
Read this entire document and the current outer `TODO_PHASE1_GPU.md`.

### Diagnosis supported by the received logs

The GTX 1650 has 4096 MiB VRAM. The gpu-v1 Gemma3-12B smoke succeeded with
16/49 layers offloaded and 2739.88 MiB CUDA model allocation. NGL 19 failed during
inference; NGL 22 failed at load. Phi4-14B's NGL 12 smoke succeeded. These are
observations for those exact artifacts/host, not guaranteed settings for other models.
The literal `ggml_cuda` banner is absent from the supplied successful log. Its absence
was a false negative in our evidence checker. The GPU itself was functioning.
The submitted wrapper checks positive offload plus positive CUDA allocation;
removing all GPU checks would be insufficient. Its claim that no Linux build ever
emits the banner is too broad: only the supplied log was checked.

We cannot guarantee zero future errors on an unobserved machine. The procedure
below prevents the identified false-negative and limits avoidable memory failures.

### Existing gpu-v1 Gemma job: preserve and resume

1. Keep the frozen gpu-v1 directory and exact GGUF/server bytes intact. Do not edit
   its protected worker, dataset, parser, prompt or manifest. Do not move answers
   into gpu-v4. If still running, leave it running; do not start a second worker.
2. If interrupted, inspect the last server log to distinguish OOM, transport error,
   completed answers followed by evidence rejection, or hardware failure. Use the
   existing launch script and reviewed `diagnostics/worker_cudafix.py`, same NGL 16,
   same model/server paths, threads 6 and original output directory. Its resume
   logic skips already completed IDs. A post-run evidence error need not invalidate
   answers; rerunning the compatible command can validate and emit the receipt.
3. Preserve `LLAMA_ARG_CACHE_RAM=0` and verbosity 4 from the inspected launch
   script. Do not add arbitrary decoding/context overrides. Never change NGL midway
   through the same experiment, substitute weights, shorten the dataset, or lower
   the 8192 context / token caps to make it fit.
4. Return the full worker tree with original manifest, raw/meta/receipt files,
   model-specific server/runtime logs, hardware evidence, launch scripts, exact
   `diagnostics/worker_cudafix.py` and `.cudafix_note.json`. The importer now checks
   actual allocation rather than the missing banner, and archives the reviewed shim.
   Do not supply a fabricated receipt for a partial run.

### New unstarted jobs: use gpu-v4, not the older worker archives

The new immutable gpu-v4 snapshot fixes CUDA evidence in both worker and importer.
It explicitly sets cache RAM to 0 and records that override in the hardware profile.
Prompt, dataset, model artifact, decoding, parser, sample size and scoring rules are
unchanged. Existing old-version experiments continue in their own frozen directories.
Never blindly copy their rows into the new hardware-bound output namespace.

Fetch the `phase1-gpu-handoff` branch into an inspection checkout. Use a new, empty
snapshot directory and verify the published archive:

```bash
cd handoff/gpu-v4
sha256sum -c SHA256SUMS
mkdir -p "$HOME/phase1-worker-gpu-v4"
tar -xzf phase1_gpu_snapshot.tar.gz -C "$HOME/phase1-worker-gpu-v4"
cd "$HOME/phase1-worker-gpu-v4"
python3 -m venv .venv
.venv/bin/python -m pip install -r configs/phase1_gpu_requirements.txt
.venv/bin/python scripts/phase1_gpu_worker.py --check
.venv/bin/python scripts/phase1_gpu_worker.py --hardware
```

Use Linux or Ubuntu/WSL2 with a functioning NVIDIA driver (`nvidia-smi`). Native
Windows is unsupported by this fcntl-based worker. Reuse the already verified CUDA
server from commit `7fe450e19`; do not rebuild or upgrade it unnecessarily. Confirm
its `--version` commit prefix. A shallow build reporting build 1 is acceptable.
Resolve actual local paths and verify the exact GGUF SHA256 against manifest before
inference. Do not use the Mac paths from the model manifest as laptop paths.

For each new model/level, define local variables for the actual server and model
folder; then choose a fixed positive NGL that passes the two-case smoke (shortest
and longest prompt). For example, for the priority small-model L2 run:

```bash
# Set SERVER and MODEL_DIR to existing, verified absolute paths on this machine.
MODEL=llama3.2-1b
LEVEL=2
NGL=99
.venv/bin/python scripts/phase1_gpu_worker.py --level "$LEVEL" --model "$MODEL" --model-dir "$MODEL_DIR" --server "$SERVER" --ngl "$NGL" --smoke
# Only after the smoke completes and emits a valid CUDA receipt:
.venv/bin/python scripts/phase1_gpu_worker.py --level "$LEVEL" --model "$MODEL" --model-dir "$MODEL_DIR" --server "$SERVER" --ngl "$NGL"
```

NGL 99 is a request to offload as much as possible, not a universal 4 GB setting.
For larger models, start conservatively (for example NGL 8 for a 7–8B model), run
only the smoke, and increase or decrease within separate NGL-specific smoke paths
before committing to a full run. Use Gemma NGL 16 / Phi NGL 12 only if their new
smokes pass. Long L2 output can need more headroom than L1. Monitor `nvidia-smi`
and host RAM/swap; close GPU-consuming apps and run one model at a time. Keep all
failed smoke evidence. Do not run an endless retry loop on OOM. If even a very
small positive offload cannot fit, record the blocker and continue another model.

An OOM after some full-run answers requires a new reviewed profile if NGL must
change; keep the original partial run, never reuse its metadata at another NGL.
A temporary network/request failure with unchanged serving identity may resume.
Do not truncate an output file. If its final JSONL line is malformed, preserve the
original bytes and report it for a reviewed recovery before restarting.

Priority remains L2 Llama3.2-1B, then Qwen2.5-7B base/domain pair, followed by the
other assigned models. Skip any model/level already complete or already active in
an old release. Gemma's existing gpu-v1 L1 job is specifically not a new gpu-v4 job.
All L2 tasks are proposals only: return them for Mac ns-3 scoring, not GPU-made
success scores. Large-model partial offload is expected to be slower than full CUDA.

## What changed locally

- `phase1_gpu_worker.py`: CUDA banner-independent proof; fixed cache-RAM override.
- `phase1_gpu_import.py`: independent matching allocation proof; preserved shim
  source/note for reviewed cudafix-v1 transfers; hardware override binding.
- `phase1_gpu_package.py`: records fixed serving overrides in new manifests.
- Regression tests include the supplied successful server log and rejection of
  CPU-only, zero allocation, zero/impossible offload and mismatched receipt values.
- gpu-v1/v2/v3 archives are unchanged. No existing model answers were rewritten.

The received partial run has only 17 main answers. The logs do not establish its
current status on the laptop; inspect the laptop before assuming it is stopped.
