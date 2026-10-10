# Full Phase 1 GitHub sync checkpoint — 2026-10-10

This is a reproducible **in-progress checkpoint**, not a final Phase 1 completion claim.
The complete project is published on `phase1-benchmark`; `main` and the existing
`phase1-gpu-handoff` archive releases remain separate and unchanged by this upload.

## How to sync without losing work

Fetch `phase1-benchmark` from `https://github.com/awiskar3/oran-llm-ran-control`.
Use a separate checkout or your own branch to inspect the checkpoint. Preserve
existing local GPU outputs and do not merge or overwrite historical result directories.
Read `TODO_PHASE1_GPU.md` for the current assignment. Do not restart completed work.

The already running gpu-v1 Gemma job may continue with its exact dataset, artifact,
protocol and fixed offload profile. Its reviewed 17-row return is preserved in
`results/phase1/gpu_transfers/gpu-v1-partial-db254cbaf6a7`; it is **not** a completed
or imported primary result. For new queued jobs, use the immutable gpu-v3 archive.
The CUDA log-marker compatibility issue is documented in
`reports/phase1/diagnostics/gpu_partial_transfer_20261009.md`; the original worker
still has the strict marker requirement. Preserve the workaround and its evidence
rather than silently claiming an unmodified worker. Final receipt validation remains pending.

## Completed work available here

- Corrected L1: 600 validated cases; L2: 240 validated tasks, 60 per environment.
- All 19 L0 configurations (450 questions each).
- Fifteen primary L1 configurations; all 19 configurations on each L1 stress set.
- Two full L1 repeat rounds for all three control models.
- Full 600-case Llama and Qwen base CPU controls, with paired runtime diagnostics.
- Statistical, parser, experiment identity, generation, evaluation and audit infrastructure.
- Full generated simulation cache additions and reproducible source archive/provenance.
- Independent review of the collaborator's historical Claude results, kept separate
  from corrected Phase 1 outputs.

## Work still running or pending

- Qwen domain CPU control: 292/600 answers sealed at this checkpoint. The Mac
  job continues; use this snapshot only for preservation, not final accuracy claims.
- L1 paraphrase controls; four primary L1 configurations assigned to collaborator.
- All 19 primary L2 runs assigned to collaborator, followed by Mac validation,
  simulator scoring, same-host controls, paired statistics and figures.
- Isolated efficiency measurements, final experiment-dependent analysis and review.
- Human annotation and external data/access/license-dependent items remain explicit
  blockers or review requirements in `requirement_checkpoint.md`.

Live CPU output and runtime logs are preserved under `results/phase1/checkpoints/sync_20261010T061331Z` with per-file hashes
and a partial-status manifest. Runtime snapshots are observations, not executable
resume instructions; never transplant PID/lock state to another machine.

## Validation and exclusions

`python -m pyflakes src/ tests/ scripts/`: PASS.
`python -m unittest discover tests`: PASS, 107 tests.
Frozen tracked data/results/reports from `2001bcb`: no modifications.
Credential-pattern review of staged content: no matches.
All committed files are below GitHub's 100 MB per-file limit.
Model weights, Python environments, lock files and machine-specific build/runtime
scratch are excluded. The pinned simulator source archive is retained for reproduction.
Model artifact hashes and obtaining/building instructions remain in the manifests.

This upload neither incorporates the collaborator's newer `main` commits into our
local branch nor replaces their results. Review both branches before any later merge.
Commit identifiers for this checkpoint are available from Git history; this document
is committed with the actual artifact snapshot. No history rewrite or force push.
