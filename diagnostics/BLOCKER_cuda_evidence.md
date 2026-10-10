# gpu-v1 blocker: CUDA evidence check is unsatisfiable on Linux/CUDA (2026-10-09)

Host: GTX 1650 4 GB, driver 595.91.07, Ubuntu 24.04, CUDA 12.9 (user-local redist), llama.cpp 7fe450e19 built with
-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75. Version string: `0.5.0-dev (build 1, commit 7fe450e19)` (shallow
checkout; core.abbrev=9, so the build number is 1 rather than upstream's count).

gemma3-12b smoke at ngl16 completed inference (2/2 rows in `results/phase1/gpu_worker/gpu-v1/ngl16/l1/smoke/`), but
`phase1_gpu_worker.py::cuda_evidence` raised "This model has no positive CUDA offload evidence".

Cause: the check requires the literal `ggml_cuda` in the server log. The log does show CUDA use
(`load_tensors: offloaded 16/49 layers to GPU`, `CUDA0 model buffer size = 2739.88 MiB`, `CUDA0 KV buffer`,
`system_info: CUDA : ARCHS = 750`), but the `ggml_cuda_init: found N CUDA devices` line is never emitted at
LLAMA_ARG_LOG_VERBOSITY 4, 5, 6 or 10 (tested with Llama-3.2-1B, -ngl 99). CUDA device init happens before the
verbosity setting takes effect (and common/fit.cpp demotes logs to DEBUG during its pre-pass). The check was never
exercised on CUDA (READY.md: "NVIDIA execution ... has not happened yet").

Not done: editing the frozen worker, adding server flags, or starting full runs without a passing smoke.
Needed from the owner: a reviewed gpu-v2 worker whose evidence check accepts e.g. `offloaded N/M layers` together
with `CUDA0 model buffer size` (or `system_info: CUDA`) lines.

Probed offload (longest L1 prompt, 8192 ctx): gemma3-12b ngl16 (3.3 GB VRAM, 76 s), phi4-14b ngl12 (3.4 GB, 101 s).
ngl19 for gemma passes the load-time fit but OOMs at inference. Logs in `diagnostics/ngl_probe/`.

## Workaround in use (2026-10-09, owner-approved by the laptop's user)

Runs go through `diagnostics/worker_cudafix.py`, which loads the unmodified frozen worker and replaces only
`cuda_evidence()` (rule `cudafix-v1`: offloaded layers > 0 and CUDA0 model buffer > 0). Each result has a
`<model>.jsonl.cudafix_note.json`, and receipts carry `evidence_rule: cudafix-v1`. Prompts, decoding and parsing
are unchanged. **Importer action needed:** `scripts/phase1_gpu_import.py:44` repeats the `'ggml_cuda' in body`
check and must accept the same rule (or a gpu-v2 release must re-certify these logs).
