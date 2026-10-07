# Current Phase 1 execution snapshot

Checked 2026-10-07 16:12 UTC. **In progress; not the final handoff.**

- L0: all 19 local configurations completed 450 items each.
- L1 main: corrected 600-item dataset validated; 14/19 configurations completed, including all six core artifact pairs and Qwen-3-8B.
- Stress generation: all 456 cases independently validated. All 19 prevalence configurations completed 300 answers each; raw/score/source/model bindings checked and uncertainty recomputed. Borderline inference is active; combined inference remains queued.
- L2 generation: 108/240 accepted tasks at the latest checkpoint (60 congestion, 48 coverage). Full target remains required; generation continues.
- Additional Phi validity diagnostic: both prespecified 60-case configurations completed and independently checked. Declared attention yields all invalid outputs; Phi-formula yields zero invalid outputs and 20% accuracy. Both results and original primary results preserved; no causal fine-tuning or faithful-reconstruction claim.
- Analysis: complete prevalence findings and reproducible Wilson figure prepared and visually inspected. Core main L1 findings remain preliminary with respect to the full 19-model/control study.
- Recovery: source-checked supervisor active. After a daemon restart, five stopped waiting stages and the subsequently stopped generator were restored using preserved retry counts; no experiment is currently marked blocked. Active simulation generation and stress inference were left untouched. Final postprocessor and isolated measurements wait for actual prerequisites. These processes do not replace final agent review.
- Git: local `phase1-benchmark` only; no push or other remote write.

Human annotations, compatible licensed external traces, vendor credentials/endpoints, second-host/frontier resources and calibrated energy instrumentation remain separate dependencies. Continue independent local work.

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
