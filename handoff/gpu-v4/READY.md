# gpu-v4 READY — CUDA evidence and memory recovery

For NEW unstarted jobs only. Existing gpu-v1 Gemma L1 continues with its original
NGL16 profile and reviewed wrapper. Do not copy its partial answers into this release.

Read the current outer TODO_PHASE1_GPU.md and the archived
reports/phase1/gpu_recovery_20261010.md for diagnosis and commands.
The corrected worker requires positive offload plus CUDA device initialization or
positive CUDA model allocation, without relying on the missing ggml_cuda banner.
Cache RAM is explicitly zero and recorded in the new hardware profile.
Dataset, artifact, prompt, decoding, parser and task counts are unchanged.

109 preliminary tests and final 110 tests pass; pyflakes passes. Fresh extraction
and worker manifest check pass for the complete 600-case L1 and 240-task L2 data.
Mac tests do not guarantee that a selected GPU offload fits: the laptop must smoke
both prompt extremes per model/level before full runs. Preserve failed smoke logs.
GTX1650 is 4 GB; use the documented conservative offload procedure.

Return full raw/meta/hardware/receipt/server evidence, plus the exact reviewed
wrapper/note when continuing gpu-v1. Mac alone scores L2 with pinned ns-3.
GPT API instructions are in reports/phase1/gpt_evaluation_handoff.md; no API
credentials or fabricated GPT results are included.
