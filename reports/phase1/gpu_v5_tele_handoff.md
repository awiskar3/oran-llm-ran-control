# Focused Tele GPU handoff (gpu-v5-1-tele-pid)

This release handles the remaining Tele-template GPU runs after the collaborator
reported that the frozen chat template starts at llama.cpp verbosity 3 but fails
at verbosity 4. The v5 protocol leaves prompts, decoding, context, token limits,
dataset, model files and evaluation unchanged. It changes only log verbosity and
how GPU execution is evidenced.

At inference startup, the evaluator records the exact `llama-server` PID and
requires `nvidia-smi --query-compute-apps` to report positive memory for that
PID. Receipts label this `nvidia-smi-compute-pid-v1`; they report no offloaded
layer count because verbosity 3 does not provide a trustworthy layer count.
The importer binds the PID to the runtime command and checks the evidence-file
hashes. A run without positive memory for that process must stop without being
reported as a GPU result. This verifies GPU memory use by the model server; it
does not claim a specific number of model layers were offloaded.

The focused queue is `tele-llama3-8b` L1 (600 tasks) plus L2 (240),
`llama3.2-1b-tele` L2 (240), and `gemma2-2b-tele` L2 (240). It deliberately
does not repeat finished base/ORANSight results or the partial Phi3.5 run. Use
the exact GGUF hashes and pinned llama.cpp build in the manifest. Use a
positive `--ngl` supported by available VRAM, record the value, and run one job
at a time. Keep outputs under `results/phase1/gpu_worker/gpu-v5-tele-pid/`.

Before the full run, run each assigned model's two-case `--smoke` command at
verbosity 3 and inspect its runtime JSON for the server PID and positive
`nvidia-smi` process memory. A smoke is only a startup/evidence check. Then run
the complete dataset with the same release and hardware profile. Do not edit
the snapshot. Return the entire versioned worker output, receipt, runtime JSON,
server logs, and hardware profile. On the Mac, validate through
`scripts/phase1_gpu_import.py --version gpu-v5-tele-pid`; the Mac performs all
L2 simulator scoring.

The change was unit tested on the Mac with mocked GPU evidence and full receipt
validation. Actual NVIDIA validation and the four full inference runs remain
pending until execution on the collaborator's machine.
