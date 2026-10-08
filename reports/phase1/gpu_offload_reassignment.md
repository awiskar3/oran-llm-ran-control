# Primary GPU workload reassignment, 2026-10-09

Owner confirms collaborator has not started the earlier TODO and requests GPU
work on the collaborator and CPU work on the Mac. All 19 full L2 inference runs
are delegated, with four unfinished full L1 runs unchanged: 4,560 L2 proposals
and 2,400 L1 answers. No local L2 primary output exists at reassignment.

## Release and scientific continuity

Use new immutable gpu-v3 for all these unstarted runs. gpu-v1/gpu-v2 are preserved,
not replaced. Default package behavior still excludes L1 on an L2-only release;
explicit include-l1 is used because the owner confirmed those runs unstarted.
The original full 600/240 datasets, GGUF hashes, frozen prompts/parsers/token
caps/seed and pinned llama.cpp source stay the same. All primary L2 pairs share
the collaborator host. GPU hardware/VRAM is not yet known; smoke tests and actual
positive CUDA offload evidence gate valid runs. No execution claim is made.

The Mac ownership file excludes all 19 primary L2 keys. The waiting old Mac L2
launchers were stopped before changing ownership; active CPU controls remain
intact. Primary stage completion waits for validated imported/scored outputs.

## Local controls and measurements

Mac CPU/Metal comparison controls require same-host observations. Since primary
L2 now comes from CUDA, a new independent 60-task Metal reference for three
controls (180 proposals) anchors Mac repeats, CPU and prompt sensitivity.
The final validator and control analyzer use that reference, never mislabel
cross-host CUDA/Mac contrasts as same-host repeats. Planned local efficiency
measurements still require both CPU and Metal, with isolated load. These small
controls do not restore bulk primary inference to the Mac.

All L2 simulator scoring stays on the pinned Mac binary/cache. CUDA request
timing is inference only, not end-to-end task latency. Separate raw receipts
preserve hardware/runtime identity through simulation scoring. Actual matched
cross-host analysis remains a tracked subsequent control requirement.

## Validation and collaboration

107 unittest tests PASS; required pyflakes PASS. Regression tests cover full
19-key delegation, no local core L2 launch, a distinct local Metal reference,
and explicit combined unstarted queue scope. Existing primary dataset/cache
validation was passed before the gpu-v2 release. gpu-v3 must be freshly extracted
and checked against its manifest before publication. Follow the live outer
TODO_PHASE1_GPU.md; return verified outputs incrementally on a separate results
branch, without historical result changes or main merges.
