# In-progress execution checkpoint

This is a recovery note, **not the final Phase 1 handoff or a completion claim**. Work remains active on the local `phase1-benchmark` branch; no remote write has occurred.

As of the 2026-10-06 execution, the corrected full L1 generator and corrected L2 generator are running. L1 has passed the normal and much of the congestion quota; the first four L2 environments were accepted after complete oracle/noise evaluation. The required targets remain 600 and 240. Preserve partial files and their generation identities; cached simulations allow compatible resumes. No partial main set may replace the required experiment.

The original full L0 results in `results/phase1/l0_v2` remain frozen. A full repeat in `l0_v3` captures the richer token/timing/finish-reason fields omitted by the original evaluator. Its last core model is currently running. Public controls have separate output paths and download manifests. Queued drivers wait for complete datasets or prerequisite results; they are not evidence of completed experiments.

Important unresolved diagnostic: the two core Tele GGUFs have no native chat template. A queued `template-probe` stage inspects llama-server's actual fallback rendering using an independent instruction. The upstream Tele cards document instruction plus newline, not role delimiters. Resolve the serving contract before interpreting those scores or beginning final L1/L2 model comparisons. If a correction changes the client/serving identity, retain prior L0 outputs and use a new result namespace. Do not edit the loaded client halfway through a multi-model process: provenance hashes must describe the code actually loaded by that process.

Stage commands and locks are documented in `reproducibility.md` and implemented by `scripts/phase1_execute.py`. Check existing locks and process ownership before restarting. All local inference is serialized; simulator generation uses four workers per generator. An idle-sleep guard currently accompanies the L2 generator. Keep the app and machine available; uninterrupted execution across app shutdown or service limits is not promised.

Remaining available work includes completion/validation of both datasets, all model runs and L2 scoring, three stress datasets/evaluations, repeats and offload/prompt controls, isolated efficiency runs after other workers finish, recomputed statistics, final figures and paper tables, and the complete requirement-by-requirement final handoff. Do not declare completion because queued drivers exist.

Genuine external or human dependencies are separate: two human audit raters, authenticated vendor endpoints, a remote frontier/GPU host and higher-precision resources, independent labeled transfer traces or a working ns-O-RAN/RIC stack, and calibrated energy/VRAM instrumentation. Provider access, host inventory, source-access evidence, blank audit materials and adapter tests document these limitations. Do not fabricate replacements.

Recent implementation checks passed 40 unit tests and pyflakes. Archive verification checked all 4,909 frozen simulator source files against their SHA256 manifest. Historical tracked v1 dataset/result paths have no diff from the original assessment commit. Repeat the required checks and historical-preservation review at final validation.
