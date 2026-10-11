# Tele models cannot start under the gpu-v4 worker (2026-10-10)

**Symptom.** Every smoke of `llama3.2-1b-tele` (NGL 99) and `gemma2-2b-tele` (NGL 99/20/16/12) exits within ~1 s, before
inference, with `llama_server: exiting due to model loading error`:

    init: chat template parsing error: Unable to generate parser for this template. Automatic parser generation failed:
    Error: Jinja Exception: The documented Tele interface requires one user instruction

The NGL fallback attempts were therefore meaningless (not a memory issue). Logs are kept under
`worker/gpu-v4/results/phase1/gpu_worker/gpu-v4/ngl*/l2/smoke/server_logs/` and `gpu-v4-logs/smoke_l2_*-tele_*.out`.

**Cause (isolated, CPU-only diagnostic, no results produced; `tele_template_diag/`).** Same binary (7fe450e19),
same GGUF, same `configs/phase1_instruction_newline.jinja` (sha256 5023c66c…), `-c 8192 --jinja --chat-template-file`:

| LLAMA_ARG_LOG_VERBOSITY | result |
|---|---|
| unset (default) | starts, listening |
| 3 | starts, listening |
| 4 | fatal: automatic parser generation renders probe conversations, the template's `raise_exception` fires |

`LLAMA_ARG_CACHE_RAM=0` makes no difference. The gpu-v4 worker hard-codes verbosity 4 (`configure_server_environment`),
the Mac runs did not, which is why the Mac's L0/L1 Tele runs with the same template hash worked.

**Not done:** editing the frozen worker/template, adding server flags, or running Tele outside the worker.

**Needed from the owner:** a reviewed release (e.g. gpu-v5) that runs the Tele keys at a verbosity that still logs the
CUDA evidence lines (`load_tensors: offloaded N/M layers`, `CUDA0 model buffer size` are info-level, so verbosity 3
should keep them; to be confirmed on GPU in that release's smoke), or another reviewed way to keep the template's
single-message guard out of llama.cpp's parser probe. Affected: L2 llama3.2-1b-tele, gemma2-2b-tele, tele-llama3-8b
and L1 tele-llama3-8b. Their base models run normally.

**Correction 2026-10-11:** verbosity 3 does *not* keep the CUDA evidence lines (libllama INFO is printed only at
verbosity >= 4 in 7fe450e19). The verbosity-3 exception therefore failed the CUDA check; see
`TELE_VERBOSITY_EXCEPTION.md` ("Outcome").
