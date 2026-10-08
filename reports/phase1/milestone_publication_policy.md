# Phase 1 milestone publication policy

Standing user authorization, 2026-10-08: publish completed, substantial milestones
to GitHub with clear documentation. Routine progress updates and individual
unfinished cases do not require a push. This extends the earlier authorization
to publish the collaborator GPU handoff; it does not authorize merging main,
force pushing, rewriting history or changing another worktree.

## Branches and preservation

- Continue implementation and Mac experiments in the current `phase1-benchmark`
  worktree. Local commits may be more frequent than remote publications.
- Publish reviewed milestone material to the separate `phase1-gpu-handoff`
  branch using ordinary commits and non-force pushes. Preserve its existing
  release commits and any collaborator updates; read its remote head before
  publication. If it has advanced independently, inspect and incorporate only
  the authorized new milestone files without rewriting the remote history.
- Keep main, historical branches, old datasets/results and other worktrees
  untouched. No merges, rebases, resets, deletions or remote configuration changes.
- Use new versioned datasets, results, reports and immutable release snapshots.
  Never silently replace an earlier snapshot or overwrite frozen research outputs.
- Do not publish weights, credentials, environments, build directories, runtime
  scratch files, or unvalidated partial experiments as final results. A clearly
  labeled partial checkpoint is not a completed milestone.

## Planned substantial publication boundaries

1. Complete, validated 240-task L2 dataset and its next immutable GPU snapshot,
   with generation/feasibility/stratum validation and simulator provenance.
2. Completed primary L1 roster, including verified collaborator imports, with
   final comparison tables, uncertainty, failure analysis and limitations.
3. Completed primary L2 roster after pinned-Mac simulation scoring, including
   raw inference provenance, scoring receipts, success/gain analyses and strata.
4. Completed reproducibility/prompt/offload controls and isolated efficiency
   measurements, with hardware, timing semantics and measurement limitations.
5. Final available Phase 1 analysis/documentation and the requirement-by-
   requirement handoff report. Human and external dependencies must remain
   explicitly incomplete where applicable.

Independent milestones may finish in another order. Combine closely related
completed items where sensible; do not delay an available dataset release needed
by the collaborator merely to combine it with an unrelated experiment.

## Checks and documentation per publication

- Review the exact staged/released file list and confirm branch ownership.
- Validate complete dataset/result membership, hashes, protocol identity and
  resume compatibility; run relevant tests/static checks for changed code.
- Record local source commit, dataset/model/simulator identities, actual commands,
  seeds, serving configuration, experiments performed, outcomes and limitations.
- Update the collaborator TODO and ownership ledger when actionable work changes.
  A new L2 release must not cause repetition of completed L1 runs.
- State what finished, what remains on each host, and what requires human review
  or an unavailable external resource. Avoid claims unsupported by actual data.
- Publish only the reviewed milestone files/snapshots; do not push the entire
  experimental cache/history merely to distribute a worker release.
- Verify the remote commit and relevant file hashes after pushing, confirm main
  remains unchanged, and record a publication receipt. Report the branch/commit
  and documentation link to the user.

The existing `gpu-v1` snapshot remains immutable. This policy is queued for the
next substantial publication; creating this local documentation alone is not a
reason for another remote push.
