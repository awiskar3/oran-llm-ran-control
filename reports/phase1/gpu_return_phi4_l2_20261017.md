# Validated `phi4-14b` L2 GPU return — 2026-10-17

The collaborator branch `phase1-gpu-results-adhyadesh` advanced to
`f53026cfa257a09ca895bd7fd94b961f6d46d768`; the full L2 bundle was added in
`92d5c5b8`. The untouched archive and its internal file-hash manifest are
preserved under
`results/phase1/gpu_imports/gpu-v4/transfers/f53026cf/`. Archive SHA256:
`86e56cb8375f7fc74434d228dc5f0b5c54f611999bce800cdaaa261cd70e0602`.
The archive checksum and every internal file checksum passed.

The Mac importer accepted the exact frozen `gpu-v4` handoff manifest and
validated the dataset, answer IDs, prompt/protocol identity, worker receipt,
hardware profile, smoke output, server launch/runtime records, and positive
CUDA offload evidence. The run completed all 240 tasks at NGL 10 on the
collaborator's GTX 1650 host. It resumed after documented suspend/reboot
interruptions without changing the experiment identity. All valid proposals
were scored with the pinned Phase 1 ns-3 simulator; there were no simulator
errors. The remaining invalid answers stay counted as failures.

| Measure | Result |
|---|---:|
| Successful tasks | 24/240 (10.0%) |
| Wilson 95% interval | 6.8%–14.4% |
| Parse-valid proposals | 118/240 (49.2%) |
| Invalid proposals | 122/240 (50.8%) |
| Mean capped metric gain | 0.1655 (stratified bootstrap 95% interval 0.1213–0.2116) |
| Feasible-reference gain | 0.1663 |
| Simulator errors | 0 |

The analysis was regenerated across the 13 complete L2 primary configurations
with the standard deterministic 10,000-replicate stratified bootstrap and seed
1234 in `reports/phase1/l2_gpu_returns_20261017_phi4/`. This is an interim
descriptive update; five of the six prespecified domain/base L2 pairs are
available, and the missing Phi3.5-mini ORANSight result means the primary
six-pair Holm family remains incomplete. No causal fine-tuning claim is made
from this single general-model result.

The same collaborator update contains complete `phi4-mini` L1/L2 bundles. The
collaborator's own note identifies these as an added general-model reference,
not a member of the frozen `gpu-v4` assignment. The model has no O-RAN/telecom
fine-tune and is not part of a prespecified pair. Those bundles were inspected
but not added to the primary result table or scored: doing so would require a
separate, explicitly identified exploratory model protocol. The primary
assignment manifest and existing results remain unchanged.
