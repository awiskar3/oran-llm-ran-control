# Focused Tele GPU handoff (gpu-v5-2-tele-pid)

This release handles four remaining Tele-template primary runs: the
600-task L1 `tele-llama3-8b`, and 240-task L2 for `tele-llama3-8b`,
`llama3.2-1b-tele`, and `gemma2-2b-tele`. It includes the current Oct 12 GPU
assignment ledger. It does not include models already completed on either
host.

Verbosity 3 avoids the startup template-probe failure previously observed at
verbosity 4. It does not change prompts, model artifacts, datasets, token
limits, decoding, parsing or evaluation rules. At inference startup the
evaluator records the exact llama-server PID and requires `nvidia-smi` to show
positive device memory allocated to that PID. Receipts use evidence rule
`nvidia-smi-compute-pid-v1`; no offloaded-layer count is inferred or reported.
This establishes GPU memory use by the server process, not a specific count of
layers on GPU.

Before each full run, run the assigned model's two-case `--smoke` command at
the exact same release, server, NGL, and hardware profile. Stop if GPU memory
is not attributed to the exact process. Then run the full 600 or 240 tasks.
Use NGL 18 for the Tele Llama3 8B on the previously reported GTX 1650; verify
current hardware first. Select an evidence-backed positive NGL for each smaller
model. Run one model at a time, preserve complete outputs/logs/receipts, and
return each full task as it finishes. Do not copy successful or partial answers
from another release into v5.2.

The collaborator must use the exact GGUF hashes and pinned llama.cpp build in
the manifest. L2 outputs are proposals only; the Mac imports and scores them
with its pinned ns-3 simulator. The collaborator must not provide simulator
success or gain values.

`phase1_gpu_worker.py --check`, archive checksums, unit tests for the
process-bound verifier, and importer receipt checks passed on the Mac. Actual
NVIDIA smoke and full inference remain pending on the collaborator host.
