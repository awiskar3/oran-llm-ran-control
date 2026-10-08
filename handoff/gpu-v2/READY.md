# gpu-v2: L2 READY

Full 240-task dataset: 60 tasks per environment, validated feasible oracle/noise evidence.
All saved no-op/noise/candidate evidence was recomputed from the pinned simulator cache.
Start only the seven L2 models assigned by this manifest. Continue unfinished L1 in gpu-v1; do not restart L1 in gpu-v2.
Extract this archive into worker/gpu-v2, prepare its environment, and use --level 2. Return unscored proposals.
All scoring remains on the pinned Mac simulator. Missing/sparse supported strata are documented in the validation report, not declared infeasible.

{
  "version": "gpu-v2",
  "handoff_sha256": "426e69aa0ea241efc05de059dd85aa5bd9db6797907db13a58ef0b6f11c4354a",
  "archive_sha256": "3d5be7c803b1d8b70e682a2fb65d33fbc8bde82b16087cf2b12bdc84f5675f92",
  "bytes": 2358102,
  "l2_state": "READY"
}
