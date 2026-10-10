# Current GPU handoff status — 2026-10-10

**gpu-v4 READY and published** on `phase1-gpu-handoff`, verified release commit
`5a90d13104f0f79e51223788c0f60551116f9c24`. Use it for new unstarted jobs.
Archive SHA256: `478b2a1128b7c03b401d74399790bb964b5a0a22cafdf02757b9fba3bed51e1a`.
Full source/results checkpoint is on `phase1-benchmark`.

## Current ownership

- Collaborator: four unfinished primary L1 configurations ×600 cases and all
  nineteen primary L2 configurations ×240 tasks. Existing gpu-v1 Gemma answers
  count toward that L1 assignment; do not restart or migrate them into gpu-v4.
- Awiskar: GPT/Codex evaluation in a separate checkout/branch, Mac CPU and local
  controls, pinned ns-3 scoring, statistics, figures, documentation and final review.
- GPT is assigned/in preparation; it is not completed. No GPT work is assigned
  to the collaborator. Existing historical Claude results remain preserved.

## Verified GPU issue and recovery

The returned GTX1650 4 GB logs prove 16/49 Gemma layers offloaded with positive
CUDA memory allocation. The missing literal banner was a false-negative checker
bug; higher offload attempts also encountered genuine memory failures. gpu-v4
fixes both worker/importer evidence checks and explicitly records cache-RAM=0.
110 tests and pyflakes pass; fresh package extraction/manifest check passes.
This validation does not guarantee memory fit on the laptop: two-case model/level
smokes are still required. No completed GPU primary results are claimed from the
received 17-answer partial transfer.

Follow `gpu_recovery_20261010.md` and the current outer `TODO_PHASE1_GPU.md`.
Copy-and-paste assignment: `friend_agent_assignment_20261010.md`.
Return complete raw/meta/hardware/receipt/log evidence incrementally. Include the
exact reviewed wrapper and note when returning gpu-v1. Mac validates and scores.
Import new-version transfers using `--version gpu-v4`; existing gpu-v1 transfers
retain `--version gpu-v1`. Never mix datasets or output versions.

---

## Historical status snapshots — superseded by the current instructions above

The following earlier checkpoints are retained for provenance; their old queue,
release and pending-hardware wording is not the current assignment.

# Current GPU handoff status, 2026-10-09

**gpu-v3 READY and published**, branch `phase1-gpu-handoff`, release commit
`f9a7df391e034f5dc2ccfd10c9b3a9f3c489a477`. This replaces the unstarted older
queues on the owner's instruction. Use the current outer TODO and gpu-v3 only.
Publication verified commit/file bytes and remote main unchanged.

- Friend: four unfinished L1 runs ×600 and all 19 primary L2 runs ×240.
- Mac: CPU controls, pinned simulation scoring, analysis/reports; limited local
  Metal control/efficiency measurements remain necessary for valid comparisons.
- Mac bulk L2 inference disabled; both primary stages now wait for GPU imports.
- Datasets/model artifacts/primary rules unchanged. Old releases preserved.
- 107 tests and pyflakes pass; extracted new archive passes manifest check.
- Actual CUDA hardware/setup/smokes/runs are pending; no GPU result claimed.

Return each completed model incrementally with raw output, sidecar, hardware
profile, receipt and logs. Prioritize L2 Llama3.2-1B and the Qwen2.5-7B base/domain
pair to unlock Mac scoring and controls. On the Mac, extract transfers into a new
isolated directory and run:

```bash
.venv/bin/python scripts/phase1_gpu_import.py \
  --version gpu-v3 --transfer-root /absolute/path/to/isolated/transfer
```

See `gpu_offload_reassignment.md`, `gpu_v3_release_validation.json` and
`gpu_v3_publication.json` for the current evidence and transition.

---

## Historical gpu-v1 checkpoint (superseded; not current assignment)

# GPU handoff execution status

Published and verified 2026-10-08 to `awiskar3/oran-llm-ran-control`,
branch `phase1-gpu-handoff`. Validated package release commit:
`faad5cab86bbaaef75f015bffa70632cce835f72`. All six release files were
compared byte-for-byte through the authenticated GitHub API. Remote main is
unchanged at `74f0ea771037b5c112b5a88cda43b48e216f3b82`.
Publication receipt: `reports/phase1/gpu_handoff_publication.json`.

The collaborator may start the four full assigned L1 runs after following the
new TODO and GPU smoke checks. L2 remains unavailable until its full release.

## Completed locally

- New complete instructions: `TODO_PHASE1_GPU.md`; historical `TODO.md` untouched.
- Frozen archive, source/dataset/model manifests and checksums: `handoff/gpu-v1/`.
- Worker validates artifact bytes, sources, datasets, prompt/decoding identity,
  full membership, extracted answers and per-model positive CUDA offload logs.
- Download helper verifies exact hashes; no model substitution.
- Importer preserves CUDA raw outputs, checks receipt/log hashes and protocol,
  and adds separate pinned-Mac simulator provenance for L2 scoring.
- Mac primary driver excludes assigned GPU models, waits for validated imported
  results, and does not mark their stages complete in their absence.
- CUDA and Apple latency tiers are distinguished in analysis.
- 95 tests and pyflakes pass; full 600-case L1 validator passes.
- Extracted snapshot --check passes on a fresh temporary directory.
- Historical data/results/reports/TODO show no modifications against 2001bcb.

## Division of work

Friend: L1 gemma3-12b, phi4-14b, tele-llama3-8b, llama3-8b now;
L2 Gemma2-2B base and both domain artifacts, Phi3.5 base/domain, and both
Qwen3-4B protocols after the complete L2 release. All are inference only.
VRAM adequacy and CUDA smoke validation remain to be checked on that host.

Mac: L2 full dataset generation and validation, other primary inference, all
L2 simulator scoring, same-host controls and efficiency, final statistics,
figures, failure analysis and documentation. Active CPU inference and simulator
generation were preserved during the reviewed queue restart.

## Returning/importing results on the Mac

Extract the collaborator archive into a new versioned transfer directory using
Python tarfile `filter="data"` (reject traversal/links as appropriate). Never
extract an unreviewed archive over the worktree. Then, from this worktree:

```bash
.venv/bin/python scripts/phase1_gpu_import.py \
  --version gpu-v1 --transfer-root /absolute/path/to/isolated/transfer
```

The importer handles complete compatible models only; smoke outputs are skipped.
L2 requires the later released manifest with all 240 tasks. It preserves raw CUDA
responses in `results/phase1/gpu_imports/`, imports primary identified records
into `results/phase1/l1_v2/` or `l2_v2/`, then scores on the pinned Mac simulator.
If a primary file already has another owner/identity, the importer refuses to
overwrite it. Resimulation resumes only under the same scoring identity.

## Publication procedure

After authentication, verify read/write access and the current remote main head.
Create a new clean handoff commit based on that head with only the new TODO,
package/manifest/checksum/READY files and this status document added. Publish
only `phase1-gpu-handoff`. Do not switch the active Mac worktree, modify main,
merge/rebase, force push, change remotes, or publish the entire experimental
cache/history merely to enable the collaborator. Record the actual remote commit
and confirm the branch and file hashes after publication. Further immutable
L2 packages can be appended with ordinary commits to this dedicated branch.

## Remaining limitations

No NVIDIA run has been executed locally (Mac has no CUDA GPU). L2 generation is
still running; the partial prefix is deliberately excluded. Human annotations
remain pending as documented in the Phase 1 audit materials. The GPU handoff is
a parallel execution milestone, not completion of Phase 1.
