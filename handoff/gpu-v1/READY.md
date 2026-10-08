# GPU handoff gpu-v1: L1 READY

The four L1 models assigned in `TODO_PHASE1_GPU.md` are delegated to the
collaborator. The Mac queue waits for their validated imports and will not
duplicate these primary runs. Start after fetching this released package.

- Frozen source commit: f4c93157 (full SHA is in manifest.json).
- L1: 600 unique cases, canonical SHA256
  cdd0cd2238e9e92a2d57943d7b6e90ad8e56a3a9f4245f70a3f3af275b7c2073.
- Snapshot SHA256: 9a25b555914adf652be0857a8b9a9ddf5f3d3691c33f4cf7393ad95adf95fb2f.
- Extracted snapshot verification: PASS.
- L1 scientific validator: PASS (600 cases, no errors).
- Source validation: 95 unittest tests PASS; pyflakes PASS.
- NVIDIA execution on the friend’s hardware has not happened yet. Run the
  hardware check and shortest/longest smoke before each full configuration.
- L2: WAIT. No partial tasks are released in this version. The later full
  240-case release has a new manifest and snapshot, not an overwrite.

Remote publication is tracked separately in
`reports/phase1/gpu_handoff_status.md`. This file documents package readiness;
it does not assert that any remote push has succeeded.
