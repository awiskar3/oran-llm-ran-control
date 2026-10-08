# Current Phase 1 execution snapshot

Checked 2026-10-08T18:31:10.427208+00:00. In progress, not final handoff.

- L2 dataset complete: 240 tasks, validated 60 per environment; interference-delay
  remains sparse at 17. All saved feasibility/noise evidence recomputed.
- gpu-v3 published and verified; four unfinished L1 runs and **all 19 L2 primary
  runs** assigned to collaborator. Older unstarted releases preserved unchanged.
- Mac L2 primary stages wait for verified imports; no bulk L2 model launch locally.
- Mac CPU Qwen base 351/600; Llama CPU 600 done; Qwen domain and paraphrases follow.
- L0 all 19 complete; main L1 15/19; all stress splits complete for all models.
- Necessary local Metal references/control/efficiency are distinct diagnostics.
- New snapshot passes fresh extraction/check; 107 tests and pyflakes pass.
- No CUDA execution or final L2 success/gain result claimed. Human/external items pending.

## Historical checkpoint before full L2 release/reassignment

# Current Phase 1 execution snapshot

Checked 2026-10-08T10:32:53.376947+00:00. **In progress; not the final handoff.**

- L0: all 19 configurations completed 450 items each.
- Primary L1: 15/19 completed 600 cases. The four missing configurations are
  delegated to the collaborator; the Mac queue excludes them.
- Stress: all 19 configurations completed prevalence (300), borderline (96),
  and combined (60); full raw/protocol/gold checks passed. Combined cases have
  one fixed cause pair, so a constant-pair reference is perfect.
- L1 controls: both full repeat rounds finished for all three controls; Llama CPU
  finished 600, Qwen base CPU is 166/600, Qwen domain CPU and paraphrases follow.
- L2: 212/240 accepted. The preserved 212-task prefix passes all non-quota
  feasibility checks; independent cache verification recomputed baseline, noise
  and candidate evidence against 15,408 sealed files. Interference delay has only
  17 cases: report its uncertainty; do not pretend it is powered or infeasible.
- GPU handoff: private `phase1-gpu-handoff` published and verified; latest TODO
  commit `0fb20392908a076fd135cfaf1532709d434b16ac`. Remote main unchanged.
  No CUDA execution or matched cross-host result is claimed yet.
- Pending full L2 release infrastructure validates all 240 tasks and cached
  evidence, re-runs tests, extracts/checks a new immutable snapshot, and performs
  a non-force milestone publication. The source-checked release watcher is active
  and waits for all 240 tasks. The future L2 manifest assigns no L1 runs,
  preventing duplicates across release versions.
- Completed Llama CPU/Metal comparison: 67/600 answer flips, accuracy 120/600
  versus 116/600; class-stratified paired bootstrap difference CI −2.17 to +0.83 pp.
  Do not infer equivalence or negligible answer drift. Detailed input-bound evidence
  is preserved in diagnostics and completed control raw outputs are locally committed.
- CUDA logging fix published; gpu-v1 requires outer-TODO verbosity export. New
  worker records verbosity and removes ambient overrides. No CUDA execution claimed.
- Latest checks: 104 tests and pyflakes PASS. Historical tracked data/results/
  reports/TODO remain unchanged against `2001bcb`. Human audits stay blank/pending.
- Local Mac branch remains `phase1-benchmark`; private handoff publication is
  now explicitly authorized at substantial validated milestones. No main merge,
  rebase, force push, historical overwrite, or remote configuration change.

Full primary L1/L2 comparisons, L2 simulations, controls, isolated efficiency,
final figures/reports and final requirement review remain outstanding. Human
annotation, external transfer labels/access, API access and public-release rights
are separate unresolved dependencies.

## Earlier checkpoints (historical statements apply at their timestamps)

# Current Phase 1 execution snapshot

Checked 2026-10-07 22:29 UTC. **In progress; not the final handoff.**

- L0: all 19 configurations completed 450 items each.
- Main L1: 14/19 configurations completed 600 cases; active partial outputs are {'gemma3-4b': 538}.
- Stress: all 19 prevalence configurations completed 300 cases; all 19 borderline configurations completed 96 cases. Both complete splits passed independent raw/gold/protocol/model checks and uncertainty analysis. Combined 60-case inference remains queued.
- L2: 149/240 accepted tasks, current environment counts {'congestion': 60, 'coverage': 60, 'interference': 29}. Generation remains active; full quota remains required. Independent 149-task feasibility/strata review records a sparse five-case interference/URLLC-delay stratum without claiming it is infeasible or powered.
- Phi diagnostic: both prespecified 60-case configurations complete, independently checked and preserved separately from original primary results.
- Expert review: blinded targeted 152-case L1 packet prepared and validated; both human forms are blank. Existing L0 human audit remains pending.
- Latest implementation checks: 88 unit tests and pyflakes passed. Historical tracked artifacts remain unchanged against `2001bcb`.
- Recovery: detached source-checked supervisor active; reviewed addition of the expert-material helper preserved all existing source hashes, active workers and recovery budgets. No jobs currently marked blocked. Remaining controls, full L2 evaluation and isolated efficiency remain waiting/running according to prerequisites.
- Scientific limitation: all combined cases have the same coverage/congestion pair. A constant pair reference is perfect; this targeted split cannot establish discrimination among different multi-fault combinations.
- Git: local commits only on `phase1-benchmark`; no push. Live L2 dataset/cache and partial model outputs remain untracked until validated checkpoints or completion.

Final full-roster comparisons, isolated efficiency, complete L2 simulations, final figures/tables and the requirement-by-requirement handoff remain outstanding. Human annotation and unavailable external resources are explicitly separate blockers.

## Earlier checkpoints and recovery history

# In-progress execution checkpoint

This is a recovery note, **not the final Phase 1 handoff or a completion claim**. Work remains active on the local `phase1-benchmark` branch; no remote write has occurred.

The corrected L1 main dataset is complete and validated at 600 items. The corrected L2 generator remains active at 20 accepted tasks toward 240. Preserve partial files and their generation identities; cached simulations allow compatible resumes. No partial main set may replace the required experiment.

The original full L0 results in `results/phase1/l0_v2` remain frozen. The full repeat in `l0_v3` captured richer token/timing/finish-reason fields and finished, as did the seven public configurations in `l0_controls`. All additional public weights are available. All 19 final native-format configurations in `l0_v4` and `l0_controls_v4` completed their 450-item runs; statistics and figures are committed. Queued drivers wait for complete datasets or prerequisite results; they are not evidence of completed experiments.

The serving diagnostic found a ChatML fallback mismatch for the Tele artifacts. All three now use the upstream documented instruction/newline interface. The independent corrected probe validated actual rendering and matching raw/chat token counts; all evidence is preserved in `serving_format_validity.md` and the two probe files. Commit `7ba5043` froze this correction and added parser/template content hashes. Do not edit the loaded client halfway through a multi-model process: provenance hashes must describe the code actually loaded by that process.

Stage commands and locks are documented in `reproducibility.md` and implemented by `scripts/phase1_execute.py`. Check existing locks and process ownership before restarting. All local inference is serialized; simulator generation uses four workers per generator. An idle-sleep guard currently accompanies the L2 generator. Keep the app and machine available; uninterrupted execution across app shutdown or service limits is not promised.

Remaining available work includes completion/validation of both datasets, all model runs and L2 scoring, three stress datasets/evaluations, repeats and offload/prompt controls, isolated efficiency runs after other workers finish, recomputed statistics, final figures and paper tables, and the complete requirement-by-requirement final handoff. Do not declare completion because queued drivers exist.

Genuine external or human dependencies are separate: two human audit raters, authenticated vendor endpoints, a remote frontier/GPU host and higher-precision resources, independent labeled transfer traces or a working ns-O-RAN/RIC stack, and calibrated energy/VRAM instrumentation. Provider access, host inventory, source-access evidence, blank audit materials and adapter tests document these limitations. Do not fabricate replacements.

Latest implementation checks passed 58 unit tests and pyflakes. Archive verification checked all 4,909 frozen simulator source files against their SHA256 manifest. Historical tracked v1 dataset/result paths have no diff from the original assessment commit. Repeat the required checks and historical-preservation review at final validation.

## Recovery checkpoint, 2026-10-06 15:35 UTC

A live check found the former experiment workers no longer running; the cause is not established. Saved outputs showed L1 generation completed and validated (600 items), L2 reached 20 tasks, all 12 core and seven added native-format L0 configurations completed. Resumed L1 inference recovered 600/600 answers for both initial Llama configurations and 530 saved Gemma-base answers. L2 generation and all waiting evaluation/control stages were restarted through tracked tool sessions with unchanged identities; live server and simulator processes were confirmed. Background `nohup` launches did not persist in this execution environment, so they are not treated as running work. The PID-bound idle-sleep guard was restarted.

The full L1 reference KPI tree scores .9883 balanced accuracy; count and traffic-only controls do not exceed .20. See `l1_dataset_findings.md`. Latest unit checks: 46 passed; pyflakes clean. Borderline search pilot v2 is active; full stress remains unexecuted pending validation. These are checkpoints, not final completion claims.

## Validation checkpoint, 2026-10-06 16:50 UTC

Five L1 configurations completed all 600 answers; the TeleGemma run continues. Low-prevalence stress generation is active; all four borderline classes passed the v3 boundary-search pilot without changing the visibility rules. The 29 overlapping necessary symptom screens are documented and a uniform post-hoc sensitivity analysis supplements, rather than replaces, the main 600-case analysis.

`scripts/phase1_postprocess.py --wait` now waits for every available experiment stage, then independently verifies full dataset sizes, sidecar identity checksums, error-free unique task coverage, control subset membership/source hashes, and all control outputs. Efficiency checks verify tier/offload consistency, frozen measurement-source identities, fixed-token repetition coverage, exact task membership, and finite durations. It regenerates analyses, figures, manifests and failure examples, and runs the required checks. Two regression tests exercise corrupt identities, duplicated rows, unresolved simulations, mislabeled tiers, foreign measurement tasks and nonfinite durations. The revised waiting process was restarted; inference and generators were unaffected.

Passing this final automation is necessary but is not itself a completion claim: the agent must still review the final figures/evidence, update all requirement statuses and paper claims, organize local result commits, and produce the final handoff. Human/external blockers stay explicit.

## Validation checkpoint, 2026-10-06 17:30 UTC

Six main L1 configurations have finished their 600-item evaluations, and Phi-3.5-mini inference continues. Low-prevalence stress generation has reached 259/300; the L2 generator has accepted 24/240 tasks. These counts are snapshots, not completed-dataset claims. The latest checks passed 69 tests and pyflakes.

Final validation now binds each result to the fresh model-artifact manifest, native template, frozen prompt/parser/output budget, and recorded source hashes. Model-manifest generation writes atomically after all model hashes succeed, preserving prior complete evidence on failure; quantization labels come from the GGUF file type. A second temporary PID-bound idle-sleep guard can accompany the final postprocessor, so sleep inhibition continues through evaluations after L2 generation exits. It ends with that owned process and does not change persistent system settings.

## Dataset checkpoint, 2026-10-06 17:55 UTC

The full low-prevalence stress split is generated and independently validated at 300 cases (270 normal, 30 faults), canonical SHA256 `f284c419ec16d3957cec897cb1b62c74581898140b9d253d298b5722623dc2a2`. Validation found no errors and documented two overlapping necessary symptom screens without relabeling cases. Dataset generation/scoring sources and simulator identity remain frozen. The waiting stress driver had no child process when it was restarted to load independent pre-inference validation for all splits; no simulation or model inference was interrupted. All 19 stress model evaluations remain queued.

Actual audit materials passed independent sample/schema/hash checks: 120 items, 40 per difficulty, with both rater forms blank and annotation pending. Latest implementation checks passed 73 unit tests and pyflakes.

## Overnight checkpoint, 2026-10-07 05:00 UTC

All 12 core L1 configurations plus the separate thinking configuration completed 600 answers each. Independent raw-reply, gold-label, task identity, and frozen-source checks passed on all 13 full files. The six remaining public configurations, robustness controls, and stress model evaluations continue through serialized inference. Current core-pair statistics retain two significant negative accuracy differences after six-pair Holm correction: Phi ORANSight minus base −10 percentage points (adjusted p ≈4.57e−5), and Qwen ORANSight minus base −12.33 points (adjusted p ≈6.95e−9). Qwen base reaches 0.3233 balanced accuracy, while its domain artifact reaches 0.20. These are artifact-specific results, not a controlled causal fine-tuning experiment. The remaining four core comparisons are non-significant, not evidence of equivalence. Public/control and full L2 findings remain unfinished.

All three stress splits are generated and independently validated: prevalence 300, borderline 96, combined 60. Boundary and combined validation recorded no generation errors; six boundary cases have overlapping necessary screens, and no attachment-count changes were found. Two boundary cases lose a necessary screen under display rounding; the original labels are frozen and a uniform supplemental rendered-visibility analysis is implemented. The combined split retains all three counterfactual removal simulations per item. L2 generation passed 56 accepted tasks toward 240 and remains active; this is a checkpoint count, not final dataset validation.

A figure failure arose from floating-point Wilson endpoint noise at accuracy 1.0. The corrected plot rejects materially invalid intervals and clips only numerical noise; regenerated figures succeed. The primary-L1 driver resumed safely after that plotting failure, preserving all answers. No remote writes have occurred.

## Recovery and evidence checkpoint, 2026-10-07 05:05 UTC

Latest checks pass 84 unit tests and pyflakes. The bounded supervisor is active for already-authorized stages, with a frozen source snapshot, three persistent recovery attempts per job, this-worktree process detection, and a PID-bound idle guard. No recovery has been necessary so far. Its presence does not certify experiments or guarantee execution through machine/app/service shutdown. Source drift stops recovery; an intended code fix requires inspecting and preserving the old runtime state before resnapshotting.

All 5,619 sealed cache entries in `cache_snapshots/20261007T050250Z.json` were independently hashed and the accepted L2 baseline/noise/candidate evidence was recomputed. A separately named 56-task recovery checkpoint matches that snapshot's canonical dataset digest; neither the snapshot nor the checkpoint replaces the full 240-task target. Completed core L1 and 11 complete low-prevalence model files have been committed with raw replies and identities. Remaining larger/public runs, stress splits, controls, L2 evaluations and isolated efficiency are still active or waiting for prerequisites. The fixed severity and core paired-effect plots were regenerated and visually inspected.

A fresh trace-collection retry reached Northeastern but still returned HTTP 403. External labels and source access remain unresolved; independent local work continues. All existing tracked historical artifact paths still have no modification/deletion/rename diff against `2001bcb`. All changes and commits remain local.

## Daemon recovery, 2026-10-07 16:18 UTC

The daemon restart stopped the supervisor, final postprocessor and several waiting L2/efficiency wrappers while leaving the generator and active stress evaluator running. Existing imported primary source hashes were verified unchanged. The old recovery state was archived before a reviewed resnapshot added only the isolated Phi diagnostic, GGUF repacker and prevalence plotting script. Existing recovery counts were retained. The detached supervisor restored the missing waiting stages using the same versioned paths, global locks and fail-safe identities; it did not restart active inference or simulation. Detailed review is in `diagnostics/recovery_review_20261007.json`. No model or simulation output was discarded and no remote operation occurred.

The generator subsequently stopped during daemon recovery and was resumed once by the supervisor at 16:20:57 UTC, preserving all 108 accepted tasks. Its log confirms the congestion quota remains complete and coverage candidate/noise search resumed. The independent cache snapshot at 16:20:16 UTC verifies 8,606 sealed entries and all 108 accepted-task evidence records; the versioned recovery dataset and manifest are committed locally.
