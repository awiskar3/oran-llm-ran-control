# gpu-v3 READY: all primary L2 inference delegated

Owner confirms prior GPU queues unstarted. Use this version for all new assigned
runs: four L1 keys ×600 and all 19 L2 configurations ×240. Do not start gpu-v1/v2
or repeat already-completed L0/L1/stress work. If an older result exists, return
it for review before duplicating it. Preserve earlier releases unchanged.

Datasets and primary artifact/protocol identities are unchanged from validated
releases. Fresh archive extraction/manifest check passes; 107 tests and pyflakes
pass. Actual CUDA hardware execution remains pending. Follow the current outer
TODO_PHASE1_GPU.md, detect hardware and complete each two-case smoke first.

Priority L2: llama3.2-1b, then qwen2.5-7b / qwen2.5-7b-oransight, followed by other
core pairs. Return each completed model promptly, unscored for L2. Mac owns all
simulator scoring, CPU controls, analysis and local control/efficiency measurements.
Keep paired primary models on the same GPU host. Never substitute model bytes,
change token/context limits, reduce cases or claim CUDA without positive evidence.

Source commit: fd3821fb99faedea3f263e879dbe5a71bb0a66bf
Manifest SHA256: 031f854b853f00a565f6c31ea47a581b4ab42a3cc807a2026d63528a99c7e667
Archive SHA256: c940757febfa98b86dfb4782672446405b86fd88a9336224825f4929034cc49b
