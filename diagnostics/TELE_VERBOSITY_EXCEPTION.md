# Tele models: log-verbosity exception (2026-10-11)

**Decision.** The laptop owner decided to run the Tele L2 configurations with llama-server log verbosity 3 instead of
the gpu-v4 worker's forced 4, rather than wait for a new worker release. This is a documented deviation from the
frozen gpu-v4 serving setup, pending review by the repository owner. Nothing else changes.

**Why.** At verbosity 4, llama.cpp 7fe450e19 probe-renders the chat template with multi-message conversations at
startup; the frozen Tele template raises on anything but one user message, so llama-server exits before inference.
At verbosity 3 (and at the default, as on the Mac runs) it starts normally. Evidence: `TELE_TEMPLATE_BLOCKER.md`,
`tele_template_diag/`.

**What is identical to every other gpu-v4 run.** Frozen snapshot bytes (fresh extraction of the verified gpu-v4
archive into `worker/gpu-v4-tele-verb3`, manifest check passes), dataset (240 L2 tasks), GGUF hashes, llama.cpp
commit/binary, Tele template file, prompt text, context 8192, threads 6, seed 1234, temperature 0, L2 cap 1024,
parser, and NGL matched to each base model's run (llama3.2-1b and gemma2-2b both ran at NGL 99). Real prompts are a
single user message, so the template renders exactly the same text as on the Mac.

**GPU use is still proven.** The unmodified gpu-v4 CUDA check runs on these server logs and requires positive
`offloaded N/M layers` and a positive CUDA model buffer (both info-level, logged at verbosity 3). The receipt's
`cuda_log_evidence` lists them.

**How it is recorded.** `diagnostics/worker_televerb3.py` loads the unmodified worker and replaces only
`configure_server_environment()` (sets verbosity 3) and `bind_hardware()` (records `log_verbosity: 3` and a
`serving_exception` with rule `televerb3-v1`). After each run it sets the receipt's `log_verbosity` to 3, adds the same
`serving_exception`, and writes `<model>.jsonl.televerb3_note.json`. Results are in their own namespace
(`worker/gpu-v4-tele-verb3/...`, bundles under `returns/gpu-v4-tele-verb3/`) and are never mixed with standard gpu-v4
files. **Importer note:** these receipts state log_verbosity 3 and must be accepted (or rejected) as this exception.

**Scope.** L2 llama3.2-1b-tele and gemma2-2b-tele, plus L1 and L2 tele-llama3-8b (downloaded by stage 2 at the laptop owner's request on 2026-10-11; NGL matched to its base llama3-8b where the smoke allows).

## Outcome 2026-10-11 15:08–15:27: the exception does NOT work (correction)

The claim above that the CUDA evidence lines are logged at verbosity 3 was **wrong**. In llama.cpp 7fe450e19,
`common_log_get_verbosity()` maps libllama's INFO messages (`load_tensors: offloaded N/M layers to GPU`,
`CUDA0 model buffer size`) to LOG_LEVEL_TRACE = 4, so they only print at verbosity >= 4, the same level that
triggers the template probe. No verbosity gives both a working Tele template and the evidence the frozen check needs.

All Tele smokes (llama3.2-1b-tele ngl99, gemma2-2b-tele ngl99, tele-llama3-8b L1/L2 ngl18..8) started and answered
both smoke cases (e.g. llama3.2-1b-tele ~125 tok/s generation, GPU-class speed), then the unmodified
`cuda_log_summary()` raised "No positive CUDA model allocation/initialization and layer offload evidence", so no
receipt was written and no full run started. The NGL fallback attempts were not memory failures. Every smoke log and
answer is kept and returned as `returns/gpu-v4-tele-verb3/*_PARTIAL.tar.gz` (0 full-run rows). No Tele results exist.

Unblocking needs a further owner decision: either a reviewed release whose evidence rule does not rely on these
log lines (e.g. nvidia-smi process-memory sampling), or one that keeps the template's single-message guard out of
llama.cpp's probe so verbosity 4 can stay.

## New CUDA evidence rule for Tele runs (proposed 2026-10-12, in force 2026-10-13)

`worker_televerb3.py` now (rule `televerb3-smi-v1`) replaces the worker's log-line CUDA check with
`nvidia-smi-process-vram-v1`: a background thread samples `nvidia-smi --query-compute-apps` every 2 s and records
the VRAM and full command line of each llama-server process in `<model>.jsonl.gpu_samples.jsonl`. Every server
launch of the model must have at least one positive-VRAM sample whose command line equals its `runtime.json`
command (same port, model path, -ngl); the evidence (sample count, max VRAM, PIDs, GPU UUID, samples-file hash) goes
into the receipt's `cuda_log_evidence`, and the receipt records `cuda_evidence_rule`. The -ngl consistency check and
everything else are unchanged.

A first smoke (llama3.2-1b-tele L2 ngl99) was started and stopped by the laptop owner before it finished; it is kept
as `ngl99/l2/smoke_aborted_owner_stop_20261012` (no receipt). The earlier failed smokes are kept as
`ngl*/l*/smoke_failed_verb3_logcheck`.

**Approval (2026-10-13).** Awiskar told the laptop owner to take charge and set the rule as needed: proof of GPU
use does not have to come from the server log; any reliable proof is enough. The rule above is therefore in force for
all Tele runs (llama3.2-1b-tele L2, gemma2-2b-tele L2, tele-llama3-8b L1+L2). Receipts carry
`cuda_evidence_rule: nvidia-smi-process-vram-v1` and `serving_exception.rule: televerb3-smi-v1`; importers should
accept them on that basis. Standard gpu-v4 runs keep the original log-line rule. The Tele runs restart with fresh
smokes (all bundles under `returns/gpu-v4-tele-verb3/`).
