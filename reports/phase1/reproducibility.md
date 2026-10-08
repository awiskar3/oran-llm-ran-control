# Phase 1 execution and reproduction

Work is confined to the local `phase1-benchmark` branch. Historical datasets and results are frozen. Generated Phase 1 artifacts live under `data/phase1`, `results/phase1`, and `reports/phase1`; model binaries and the isolated simulator build are not committed. No command in the stage driver pushes, merges, rebases, or changes branches.

Use the existing `.venv/bin/python`. The execution driver checks the branch, holds a per-stage lock, serializes local inference, records timestamped command logs, and writes a completion record only after every command in that stage succeeds. A completion record establishes successful execution of that version of the driver; it does not replace dataset validation or the final requirement review.

```sh
.venv/bin/python -m pyflakes src/ tests/ scripts/
.venv/bin/python -m unittest discover tests
.venv/bin/python scripts/phase1_execute.py --stage manifest
.venv/bin/python scripts/phase1_execute.py --stage generate-l1
bash scripts/phase1_run_l2_generation.sh
.venv/bin/python scripts/phase1_execute.py --stage evaluate-l0
.venv/bin/python scripts/phase1_execute.py --stage evaluate-l1 --wait
.venv/bin/python scripts/phase1_execute.py --stage evaluate-l2 --wait
.venv/bin/python scripts/phase1_execute.py --stage public-l0 --wait
.venv/bin/python scripts/phase1_execute.py --stage public-l1 --wait
.venv/bin/python scripts/phase1_execute.py --stage public-l2 --wait
.venv/bin/python scripts/phase1_execute.py --stage controls-l1 --wait
.venv/bin/python scripts/phase1_execute.py --stage controls-l2 --wait
.venv/bin/python scripts/phase1_execute.py --stage stress --wait
```

Run efficiency only after generation and other inference jobs have finished. Concurrent simulator load invalidates the isolated-tier interpretation. The efficiency stage measures CPU and Apple Metal separately, including uncached simulation for L2 task latency; it excludes model startup and does not represent a live RIC control loop.

```sh
.venv/bin/python scripts/phase1_execute.py --stage efficiency
.venv/bin/python scripts/phase1_analyze_efficiency.py
.venv/bin/python scripts/phase1_figures.py
```

The commands above describe the configured pipeline, not a declaration that every stage has finished. The final handoff and result identities determine which datasets, output versions, and serving configurations constitute the final experiment. Diagnostic and superseded outputs remain separately identifiable.

`--stage awake-guard` can temporarily inhibit idle sleep while the single L2 generator in this worktree runs. It uses `caffeinate`, changes no persistent power setting, and releases the assertion when the generator exits. Closing the lid, quitting the app or a usage interruption may still interrupt execution. Completed files and compatible caches survive; restart only after checking the existing job and experiment locks, not by launching competing writers.

The simulator uses an isolated copy of ns-3/5G-LENA. `simulator_build.json` records compiler, SDK, upstream revisions, binary and scenario hashes. `simulator_source_manifest.json` and `data/phase1/simulator_source_v2.tar.gz` preserve the copied source, including the pre-existing NR working-tree modifications documented in `frozen_sources/nr_worktree.patch`. Reconstruct from these artifacts rather than assuming a clean checkout of the upstream revisions reproduces the executable. Follow `scripts/phase1_sim_env.sh` for runtime paths. Every final simulation fixes `ns3::NrUeRrc::BwpSwitchHysteresis=1000`; the evidence for this control is in `carrier_routing_validity.md`.

For an independent rebuild, extract the archive into a new local source directory and pass its `ns-3-dev` directory to `scripts/phase1_build_sim.py --source`. Also pass `--recorded-build reports/phase1/simulator_build.json`, a new `--build-dir` inside this worktree, and a new `--manifest-out`. The script verifies archived source files before building and supports their absent `.git` metadata using the recorded revisions. Do not rebuild the executable used by an active experiment. The frozen original build manifest is retained; a rebuild records its own binary hash. Matching source is necessary but does not promise bit-identical executables across different compilers, SDKs or machines.

Each result sidecar binds the dataset bytes, prompt/protocol, model configuration and weight hash, parser, token budget, seed, context, serving settings, relevant source files and executable identity. Incompatible resumes fail. Result locks prevent two writers for the same model output. Generation manifests separately bind sampler settings and preserve accepted cases across compatible resumes. Do not copy answers between versions because item IDs happen to match.

L0 reconstruction uses the pinned source revision and parquet hash in `data/phase1/l0_manifest.json`, with seed 0 and 150 items per difficulty. The 120-item audit forms are blank human-annotation material. Only genuine independent annotations may be analyzed; the tooling must never populate them with model judgments represented as human labels.

Statistics use exact paired McNemar tests, a six-pair Holm family, explicitly named paired Bayesian credible intervals, and deterministic 10,000-replicate stratified bootstrap intervals. MDEs are planning approximations, not equivalence bounds. Headroom uses measured reference performance where required. A sampled finite-search oracle is conditional on its candidate set and is not a global optimum.

External provider credentials, a second GPU/cloud host, reliable energy metering, and compatible independently labeled transfer records are separate dependencies. Their absence must remain explicit in the handoff. Source-access diagnostics and adapter validation are not substitutes for external-transfer accuracy results.

The historical cross-machine investigation in `reports/level2planning/cross_machine_repro.md` compared 57 shared v1 cases: only 6 had identical per-UE results. Static attachment, pathloss and traffic matched in static cases, while dynamic SINR, MCS, BLER, throughput, delay, loss and jitter differed. Among 49 tasks sharing the same intent, 37 collaborator no-op values fell within the original start-time perturbation band. Example URLLC delays were 8.75 versus 8.27 ms for congestion-1; coverage-11 eMBB delivery was .017 versus .175. These are historical observations, not a new paired validation of the corrected Phase 1 simulator. The platform explanation is plausible, but that report does not establish an isolated causal mechanism. New Phase 1 results must use the same pinned executable/cache identity throughout generation and scoring. Fresh cross-host inference and corrected-simulator comparisons remain unavailable without the other host.

For long executions, `--stage efficiency --wait` now waits for completed generation, primary/public evaluations, repeats/offload/paraphrase controls and stress stages, and checks this worktree for active simulation/inference workers. Without `--wait` it fails while those prerequisites are incomplete. This is a measured-load isolation guard, not a promise that the laptop is free of unrelated user processes; runtime hardware/health context must still accompany the measurements. The stage regenerates efficiency analysis and figures after successful measurements.
# Final control validation

`scripts/phase1_analyze_controls.py --level 1` (or `--level 2`) validates complete result membership, sidecar checksums, exact prompt hashes, identical host/artifact/parser/seed/context/server identities, and fixed control-subset membership before recomputing flip rates. Only the named prompt variant or CPU-offload setting may change. Final postprocessing runs this analysis independently of the execution-stage completion markers. Both parsed-answer and raw-text flips are reported with result/identity hashes; Wilson intervals apply to the parsed flip rate. L2 repeat controls compare parsed proposals and do not claim new simulation-backed success rates.

Stress execution validates each full generated split independently before launching model inference. Invalid quotas, mismatched simulator/generator identity, or unsupported counterfactual evidence stop the stage before expensive evaluation. Final postprocessing repeats these checks. Existing active stages record their imported driver hash; resume after a driver change is safe only with compatible dataset/result identities and no competing writer.

The stress stage prepares and validates all three independent splits before requesting the shared inference lock. This overlaps simulator work with primary model inference rather than holding later dataset generation behind the full stress roster. Each generator still uses four workers, all required dataset sizes/protocols are unchanged, and final efficiency waits for all generators. Non-isolated request timings collected during this overlap remain descriptive.

Cache snapshots additionally bind each accepted L2 task to its baseline, three start-time noise probes and every oracle candidate. The snapshotter recomputes no-op measurements, probe values/margins, candidate summaries, metric values, harm, success and robustness from cached reports before recording membership. Wall-clock simulation duration is excluded from physical-report equality. A partial snapshot records its actual accepted count and cannot stand in for the required 240 tasks; final postprocessing repeats this evidence check on the full dataset.

Uncached L2 task-latency simulations write into `data/phase1/sim_cache_task_latency/<tier>/<model>`, with that namespace bound in measurement provenance. They never write into the generation/scoring cache: `use_cache=False` bypasses lookup but the simulator client still saves a fresh report. This separation preserves earlier cache checksums as well as physical evidence. Final validation rejects L2 measurement identities using the benchmark cache. No task-latency experiments had begun when this correction was made.

For overnight observation, `.venv/bin/python scripts/phase1_progress_watch.py --hours 12` appends five-minute checkpoints to `reports/phase1/runtime/overnight_progress.jsonl`: written row counts, pending final-line flags, owned process start times/commands, stage markers and memory/swap context. It neither launches/restarts jobs nor certifies data. Newline-terminated counts deliberately exclude an in-progress append; independent final validation remains mandatory. The imported watcher source SHA256 accompanies each checkpoint.

Final main, stress and repeat-control validation independently reparses each stored raw response using the frozen parser, checks L0/L1 correctness against the actual dataset answer/label, and checks L2 proposal validity/knobs against extraction. A matching sidecar alone does not excuse inconsistent saved scores. This validates the supplied benchmark key, not factual correctness of unaudited human judgments.

## Bounded recovery for long executions

`.venv/bin/python scripts/phase1_supervise.py --hours 168 --max-restarts 3` observes the already-authorized L2 generator, available inference/control/stress/efficiency stages, and final postprocessor in this worktree. It leaves live processes intact and starts only missing unfinished entry points, with the existing stage/writer locks and inference serialization. Retries preserve datasets, answers, and identities; no answer copying, size reduction, remote write, or destructive cleanup occurs. Three recovery launches per job is a persistent limit, not permission to ignore an identity or scientific error. Exhausted jobs are recorded as blocked for diagnosis, while independent jobs continue.

The supervisor freezes hashes of repository Python, simulator scenario, and serving-config sources; branch or source drift stops recovery. Source changes require an explicit local review and versioning of the old `supervisor_state.json` before a new snapshot can run. Runtime state and timestamped events/logs are in `reports/phase1/runtime`. A temporary guard is bound to the supervisor PID and changes no permanent sleep setting. At its seven-day observation deadline, running experiments are left intact. Final experiment validation and the agent's requirement/evidence review remain mandatory; completed stage markers do not establish research completion. This recovery process also depends on the host and execution environment remaining available.

The newly observed Phi positional-configuration discrepancy has a separate prespecified artifact sensitivity: `scripts/phase1_phi_diagnostic.py --run`. Two local GGUF copies add the declared factor tensors without altering learned weights, using two attention factors fixed before inference. This process uses the same inference lock as the main stages and writes only `results/phase1/phi_longrope_v1`. It is not part of the 19 primary configurations or six confirmatory pairs. The primary model identity was checked against the diagnostic protocol's original-artifact SHA256 before launching; datasets and outputs retain separate identities. Review this supplemental result and its raw replies before the final handoff; the primary postprocessor alone does not certify this additional diagnostic.

## Completed Llama runtime control, 2026-10-08

On all 600 corrected L1 cases, Llama3.2-1B changes 67 parsed/raw answers between
Metal ngl99 and same-host CPU ngl0: 11.17%, Wilson 95% interval 8.89–13.94%.
Its accuracy changes from 120/600 to 116/600 (CPU minus Metal −0.67 percentage
points); only 24 pairs change correctness (14 losses, 10 gains). The 10,000-replicate
class-stratified paired bootstrap interval is −2.17 to +0.83 points, seed 1234.
The descriptive exact McNemar p-value is 0.5413; this is not evidence of equivalence.
Answer flip rates must not be substituted for accuracy differences or paired-test
discordance. This result contradicts a blanket assumption of negligible answer
drift across runtime profiles. It does not establish causal isolation of every
backend detail. Same-host repeats show seven flips against the primary run and
two between repeats, while all completed Qwen repeat contrasts show zero flips.
Other CPU/prompt controls remain pending. Input hashes, paired counts and
uncertainty are recorded in `diagnostics/llama_cpu_metal_accuracy_20261008.json`
and `diagnostics/l1_controls_partial_20261008.json`; primary results are unchanged.
