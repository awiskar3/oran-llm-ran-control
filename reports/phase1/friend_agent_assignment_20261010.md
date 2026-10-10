# Exact collaborator agent assignment — 2026-10-10

GPT/Codex evaluation is owned by Awiskar in a separate checkout. Do not run GPT.
Your assignment is local NVIDIA GPU inference for the remaining Phase 1 models.

1. Fetch the latest `phase1-gpu-handoff` branch into an inspection checkout,
   without merging or overwriting your existing runs. Read the outer
   `TODO_PHASE1_GPU.md`, `reports/phase1/gpu_recovery_20261010.md`, and
   `handoff/gpu-v4/READY.md`. Use gpu-v4 for NEW unstarted jobs only.
2. Inspect current processes and outputs first. Preserve and resume the existing
   gpu-v1 Gemma3-12B L1 job using its exact original model/server, NGL16 and
   independently reviewed CUDA wrapper. Do not start a duplicate, move its rows
   into gpu-v4, or edit its frozen files. Preserve any other existing runs too.
3. The missing `ggml_cuda` banner was a checker false negative; supplied logs
   prove CUDA allocation and positive offload. gpu-v4 fixes that check without
   dropping GPU verification. Higher layer counts also caused real 4 GB VRAM
   failures: do not use NGL99 universally for large models.
4. For each new model/level, verify exact model hashes and pinned llama.cpp
   commit 7fe450e19. Run the two-case smoke before a full run. Select a fixed
   positive offload that fits; keep context8192, threads6, seed1234, temperature0,
   L1 cap128 and L2 cap1024. Keep failed smoke logs. Run one model at a time.
   If nothing fits, document the exact blocker and continue another model.
5. Finish the four missing primary L1 configurations, 600 cases each:
   gemma3-12b, phi4-14b, tele-llama3-8b, llama3-8b. Existing compatible answers
   belong to those runs; do not discard or repeat them. The other fifteen L1,
   all L0 and all L1 stress runs are already complete and must not be repeated.
6. Run all nineteen assigned primary L2 configurations on all 240 tasks; the
   exact keys are listed in the TODO and frozen manifest. Prioritize L2
   llama3.2-1b, then qwen2.5-7b and qwen2.5-7b-oransight. Keep matched base/domain
   models on the same GPU host. Return proposals only; do not run ns-3 scoring.
7. Return each completed model promptly with raw JSONL, metadata, receipt,
   hardware profile where applicable, original manifest, server/runtime logs
   and checksums. For gpu-v1, also include the exact reviewed CUDA wrapper,
   launch configuration and cudafix note in the self-contained transfer.
   Preserve partial outputs and report errors; never fabricate completeness.
8. Commit results and provenance on your own separate results branch, and push
   that branch so we can fetch it. Do not merge, rebase, force-push, modify main,
   overwrite historical Claude outputs, or mix release/result namespaces.

Awiskar handles GPT/Codex, Mac controls, all simulator scoring and final analysis.
Work can proceed in parallel. Send the results branch name and completed model/
level counts at each meaningful milestone. Do not wait for the entire queue to
finish before returning completed models.
