# ORAN-LLM-Bench: A Standardized, Simulation-Grounded Benchmark for Evaluating LLMs in O-RAN Systems

**Research draft.** Numerical results belong to the generated per-level tables,
with their dataset hashes and completion flags. This draft must not be treated
as a completed evaluation or a submission-ready manuscript while experiments,
human audit, or external-resource requirements remain outstanding.

## Abstract

We study the capabilities needed to turn specification knowledge into network
diagnosis and configuration decisions. ORAN-LLM-Bench separates these into
three tasks: multiple-choice specification questions, interpretation of static
simulated measurements, and configuration proposals scored by re-simulation.
Its central comparisons pair six published telecom/O-RAN artifacts with their
registered general instruct baselines. Corrected scenario generation balances
UE counts and traffic nuisances, keeps simulated slice routing fixed, and
requires observable faults and feasible operator intents. Exact paired tests,
multiple-comparison correction, paired uncertainty, stratified bootstrap and
planning MDEs constrain the conclusions. The benchmark measures quantized
artifacts under explicit serving protocols; it does not establish field safety,
full-precision equivalence, or live RIC actuation performance.

## 1. Introduction

Specification knowledge is useful for O-RAN applications, but a model that
answers a question correctly may still fail to interpret measurements or
select a beneficial action. The three-level design separates these abilities
so that strengths and failures remain visible. The simulation scorer evaluates
an actual proposed configuration rather than similarity to a reference answer.

The artifact contributes a controlled scenario design, paired artifact-level
comparisons, an identified and resumable experiment protocol, and analysis
that distinguishes unsuccessful reasoning from extraction and serving failures.
Publication of the branch, a licensed dataset release and claims about
unavailable proprietary/frontier models are separate from local execution.

## 2. Background and scope

The measurement input is KPM-like, not an encoded E2AP/E2SM-KPM indication.
Its throughput, delay, loss and jitter are end-to-end flow statistics, not QoE.
Transport-block SINR is a proxy for a reference-signal measurement; FlowMonitor
delay is not RLC SDU delay. There are no O1 PM/FM alarms, temporal inference,
validated mobility/handover scenarios or live E2SM-RC control messages.
L2 changes power, spectrum allocation, numerology, scheduler and cell-power
offsets in an offline simulator; these are configuration proposals rather than
a demonstrated standards-compliant per-UE RC action path.

Relevant work includes ORAN-Bench-13K, ORANSight-2.0, Tele-LLMs, ns-O-RAN,
OpenRAN Gym/Colosseum, 6G-Bench and its small-model scaling follow-up. Source links and the original research bibliography are
in `phase1_benchmark_plan.md`; the final manuscript requires author review of
the precise related-work and contribution claims.

The primary-source bibliography is pinned in
`external_source/references.bib`, with retrieval/version records in
`external_source/literature_metadata.json`. `literature_notes.md` distinguishes
checked metadata and source scope from quantitative claims still requiring
author verification, and records the current TNSM format guidance.

[6G-Bench](https://arxiv.org/html/2602.08675v1) evaluates network-level decisions through task-conditioned multiple-choice questions. Its [small-model follow-up](https://arxiv.org/abs/2603.02156v2) also studies edge efficiency. Telecom reasoning, network-decision benchmarking, size scaling and edge profiling are therefore established neighboring directions; this work cannot claim that prior benchmarks assess only factual knowledge. Our proposed distinction is the combination of nuisance-controlled per-UE telemetry diagnosis, six paired domain/general artifact comparisons and one-step configuration proposals scored by ns-3/5G-LENA re-simulation, with explicit intent and harm constraints. This distinction is relative to the inspected methods, not a claim of first-of-its-kind coverage across all literature. We do not execute multi-turn policy or UAV missions. Final claims depend on completing L2, robustness controls and independent validity checks. See `6g_bench_comparison.md` and the recorded primary-source retrievals.

## 3. Benchmark design

![Three-level evaluation pipeline](figures/benchmark_pipeline.png)

### 3.1 Knowledge

L0 freezes 450 ORANBench questions, 150 per difficulty, using seed 0 and
stable source row IDs. `data/phase1/l0_manifest.json` records the exact source
revision, parquet digest, sampling rule and evaluated subset. The primary
response protocol requests one option number with an eight-token cap. This
strict output contract may penalize verbose or reasoning configurations;
invalid and length-truncated responses must accompany the accuracy table.

The source questions were model-generated. Two independent human raters are
to audit 120 stratified items. Blank materials, evidence instructions and
adjudication infrastructure are provided. Human labels must not be inferred
from model agreement. Until those annotations exist, item-error estimates,
audited accuracy and conclusions about gold-label correctness are pending.

### 3.2 Interpretation

The corrected main L1 design contains 600 targeted items: five classes,
two cell counts, three shared UE-count bins, two traffic mixes, two severity
settings and five replicates. Each class has identical configured nuisance
and joint-nuisance distributions. Traffic rates scale inversely with slice UE
count so that extra UEs do not mechanically imply extra per-cell offered load.
Application payload load and realized FlowMonitor load are recorded separately.

The unchanged visibility filter rejects intended faults that are not apparent
in the measured snapshot. This creates a diagnosable-case distribution rather
than a representative deployment prevalence. Normal cases span generous and
constrained healthy capacity. Severity uses known radio/geometric or capacity
axes with independent stochastic channel realizations. Per-severity results
are difficulty curves, not assertions that every seed worsens monotonically.

The initial simulator placement correlated slice parity with cell assignment.
Contiguous per-cell placement removes that coupling. Calibration also found
that automatic same-cell BWP switching could override the intended QoS slice
routing. Final scenarios disable this unplanned behavior with an explicit
hysteresis setting. Failed pilots, routing diagnostics and excluded early L2
tasks remain available; `carrier_routing_validity.md` gives the evidence.

Separate low-prevalence, near-boundary and combined-fault splits assess false
alarms and diagnostic robustness. Combined coverage/congestion cases require
removal-of-cause counterfactuals and a separate multi-cause response schema;
their scores are not pooled into the single-label primary metric.

### 3.3 Decisions

L2 targets 240 distinct environments, 60 per environment type. A finite
oracle search evaluates one-knob sweeps and 30 random multiknob candidates.
Three traffic-start perturbations estimate a task-specific noise margin.
Acceptance requires a robustly degraded no-op and at least one robustly
successful feasible candidate without harm to the guarded slice.

Intent families are balanced among actually feasible supported choices.
Unsupported combinations and sparse strata are reported rather than filled
with invented tasks. Complete oracle and noise simulations are required;
execution errors are retried and remain resumable, not treated as evidence
of infeasibility. Model proposals are validated and re-simulated in the same
identified environment. The oracle is a finite search, not a global optimum.

### 3.4 Extraction and provenance

All models at a level receive the same task text, output cap and parser.
Invalid outputs count as errors. The primary parsers and any controlled
multi-cause schema are versioned. Historical as-run/parser-v2 differences
are retained, with fresh comparisons generated without editing frozen v1
results. Transport and simulator errors are distinct from task failures.

Dataset, prompt, artifact, parser, serving and simulation identities precede
resume. An overlapping row ID does not authorize adopting an old answer.
Actual GGUF metadata, native-template hashes and missing-template cases are
recorded in the model manifest. Exact copied simulator sources and the
pre-existing NR helper patch accompany upstream commits and binary hashes.

## 4. Evaluation framework

Primary comparisons retain the six registered domain/general-instruct pairs.
Additional public controls explore size, newer families, reasoning mode and
a larger telecom artifact; added comparisons are exploratory. These are
comparisons of published artifacts, not randomized interventions on a common
training recipe. In particular, a general instruct baseline need not be the
exact pretraining parent of a telecom model with its own continued pretraining
and instruction tuning. Template and training-recipe differences are threats
to causal attribution and require explicit reporting.

Accuracy is primary for L0, balanced accuracy with macro-F1 and Cohen's kappa
for L1, and intent success without harm for L2. Prediction concentration,
invalidity, truncation and example copying characterize output failures.
L2 reports robustness and guard violations separately. Its legacy capped
gain convention assigns binary recovery to infinite-delay baselines; this
must not be described as ordinary continuous normalized improvement.
Secondary gain inference also reports a fixed finite-baseline subset.

The legacy gain denominator uses the best candidate metric even if that
candidate harms a guarded slice. An additional secondary gain uses the best
guard-feasible candidate as its reference and receives paired bootstrap
inference. Model-action harm remains separate: normalizing to a feasible
reference does not turn a harmful action into a success.

Single proportions receive Wilson intervals. Paired comparisons use exact
McNemar tests, discordant counts, Jeffreys paired posterior credible intervals
and 10,000 deterministic within-stratum bootstrap replicates. Holm correction
uses the predeclared six-pair family per level. Planning MDEs use alpha .05,
80% power and the conservative first Holm threshold. Non-significance is not
evidence of equivalence or an upper bound on all possible improvements.

With no observed discordant items, the plug-in MDE approximation degenerates.
Its table entry is null, with a Wilson-discordance sensitivity reported
separately. Agreement on the observed sample does not imply unlimited power
or establish equivalence.

Headroom uses empirical current-dataset reference rows: four-way chance and
one for L0; chance and the cross-validated KPI tree for L1; the expected success
of a uniformly random evaluated candidate and the feasible finite-oracle
ceiling for L2. Joint bootstrap resampling retains covariance with reference
rows. The tree is a solvability reference rather than an LLM performance
target. Its normalization interval is conditional on its observed out-of-fold
predictions and does not refit the tree within each bootstrap replicate.

Reproducibility controls repeat three configurations on full L1 and a fixed
L2 subset, compare CPU-only/Metal offload, and use two fixed instruction
paraphrases on 60 stratified items. Parsed flip rates have aligned denominators
and uncertainty. Cross-host and higher-precision controls require suitable
resources and are not inferred from agreement on one machine.

Efficiency is tier-specific. Fixed-token streamed microbenchmarks measure
TTFT, decode rate and sampled server RSS. Separate steady-state task runs
observe prompt construction, inference, parsing and uncached L2 simulation
on one clock. These are offline benchmark latencies, excluding model load,
not live network actuation latency. Primary runs alongside generation provide
descriptive request latency only. Energy, independent VRAM and API cost remain
unavailable unless measured with suitable tooling and actual provider usage.

The full benchmark accuracy axis in the efficiency Pareto figures comes from
the Metal experiment. CPU timing panels use that artifact performance reference,
not a claim that CPU accuracy is identical. Actual CPU task-subset scores and
the three-model offload flip controls are reported separately; numerical
agreement for every artifact is not assumed.

## 5. Results

Use `l0_models.csv`, `l1_models.csv`, `l2_models.csv`, their paired/stratum tables,
stress reports, flip-rate records and efficiency tables. Only rows explicitly
marked complete belong in headline comparisons. Figures are generated from
those tables by `scripts/phase1_figures.py`: headroom, format failures, paired
effects with MDE, confusion matrices, severity, L2 strata/robustness and measured
tier-specific Pareto fronts. Missing measurements are not zeros.

The first fully executed L0 artifact set showed mixed domain effects and
substantial format failure for the Tele configurations. Corrected output
records and native-template validation are necessary before interpreting
those gaps. A reasoning configuration that exhausts the eight-token budget
without a final option demonstrates failure of this output contract, not
absence of knowledge. Final numerical claims must use the final identified
result set and distinguish these effects from specification contamination.

## 6. Discussion and limitations

The interpretation task can fail through label collapse, numerical reasoning,
format extraction or a serving mismatch. Baseline solvability and prompt
controls address different explanations; one cannot establish the others.
Every negative and contradictory result remains part of the record.

The synthetic carrier widths calibrate capacity but do not claim a deployable
FR2 channel plan. Source-generated questions, finite oracle coverage, selection
on observable symptoms, fixed traffic, sparse feasible strata, artifact
quantization and host differences limit generalization. External transfer
requires independent measurements and defensible label evidence. Current
trace-access and ns-O-RAN runtime dependencies are documented separately;
no compatible external dataset or frontier/API results are fabricated.

## 7. Conclusion and artifact appendix

This benchmark distinguishes specification answers, measurement interpretation
and simulator-scored proposals under an explicit statistical and provenance
protocol. Its final conclusions must follow the executed evidence and retain
unavailable-resource and human-review limitations. Phase 2 can extend temporal
telemetry, real encoded control paths and independently validated transfer.

The artifact appendix comprises the authoritative plan, frozen protocol,
datasheet, source/data/model manifests, exact commands, raw model replies,
simulation caches, analysis scripts, generated figures and final handoff.
The local branch has not been published; release licensing and author review
remain separate decisions.

## Executed result checkpoint

All 19 local configurations completed the frozen 450-item L0 subset.
Qwen2.5-7B-ORANSight scored 76.44%, versus 71.56% for its comparison base;
the +4.89-point paired difference had Holm-adjusted p=.0641 across six
primary comparisons. Three primary artifact pairs had significant negative
differences: Tele-Llama-1B -32.00 points, Tele-Gemma-2B -16.00, and
Phi-3.5-ORANSight -15.33. Non-significance is not equivalence. Full intervals,
discordant counts and MDEs appear in `l0_pairs.csv`.

The thinking configuration produced no valid answers under the eight-token
cap. This measures the strict-answer protocol, not unrestricted reasoning.
Native Tele format correction did not improve the 1B result; fallback evidence
is preserved. Human audit remains pending. Read-only historical parser
comparisons are reproduced in `historical_parser_sensitivity.md` and must not
be pooled with the new datasets.

The complete 600-item corrected L1 dataset passed factorial and observed-count
checks. The fixed five-fold KPI tree reached .9883 balanced accuracy;
nuisance-only count/traffic controls did not exceed .20. This validates
solvability within the selected synthetic distribution, not external validity.
Final L1/L2 model and stress conclusions remain pending.

The necessary visibility screens overlap on 29 of 600 L1 cases, principally
interference with slice-imbalance symptoms. This does not independently prove
that the controlled-mechanism labels are wrong, but rules out a claim that
those screens define disjoint diagnoses. All primary labels/cases are retained.
A uniform post-hoc screen-exclusive sensitivity uses 571 cases and class-weighted
paired balanced-accuracy bootstrap inference; its McNemar tests ordinary
accuracy and forms a separate exploratory six-pair family. Alternate labels
receive no extra credit. Independent causal/diagnostic adjudication remains
a limitation, alongside the high conditional KPI-tree solvability score.

## Completed core L1 checkpoint (2026-10-07)

All six primary domain/base comparisons now have full 600-item evaluations. Qwen-2.5-7B base scores .3233 balanced accuracy and .2661 macro-F1, versus .20 and .0667 for its ORANSight artifact. Phi base scores .20 balanced accuracy versus .10 for its domain artifact, which has 50% invalid outputs. These two paired accuracy differences are negative after six-pair Holm correction (−12.33 points, p≈6.95e−9; −10 points, p≈4.57e−5 respectively). The other four primary comparisons are non-significant; this does not establish equivalence. Five remaining public configurations and prompt/offload/repeat controls are unfinished; Qwen-3-8B has also completed its full 600-item run, so scale and robustness conclusions remain pending. The separate thinking configuration exhausts the 128-token L1 contract without a valid label in all 600 cases. `l1_model_findings.md` and identified raw replies support these statements.

The full 96-case near-boundary stress split passes physical-generation validation. Two slice-imbalance cases lose their necessary symptom screen after display rounding. Their original targets and full-split scoring remain frozen; a uniform supplemental analysis excludes the same two cases for every model, retaining 94 cases. This diagnostic is post-hoc, not human adjudication. Macro metrics for the boundary split average over its four represented fault classes rather than an absent normal class. All 19 low-prevalence configurations are complete and exhibit both pervasive false alarms and missed detection. Phi-4-14B detects 30/30 faults with 23/270 normal-case false alarms (precision .5660); only 9/30 faults receive the correct root cause, and its overall accuracy of 85.33% is below the 90% all-normal reference. Balanced accuracy is .4222 versus .20 for all-normal prediction. This separates fault detection from root-cause diagnosis on a finite synthetic split. All 19 borderline configurations are now complete; combined evaluation remains queued.

The Phi artifact audit additionally identifies a configuration threat: its released Llama-layout GGUF lacks LongRoPE factors declared by the current upstream source, while its invalidity is concentrated in longer L1 reports. The primary as-released-artifact difference remains reported, alongside a separately frozen configuration diagnostic. Without confirming the original training/export settings, neither missing-factor causation nor a faithful reconstruction is established. See `phi_artifact_validity.md`; do not interpret the Phi gap as an isolated fine-tuning effect.

The separately prespecified Phi sensitivity is complete on 60 fixed cases: the explicit upstream attention setting produces 60 invalid outputs, whereas the official-Phi-formula setting produces no invalid outputs but only 20% accuracy. Original learned tensor bytes and primary results remain preserved. This is configuration sensitivity, not proof of a faithful reconstruction or a confirmed causal failure mechanism.

All 19 near-boundary stress configurations now have complete 96-case outputs. Balanced accuracy spans 0 to .28125 over four fault classes; constant fault prediction scores .25, and uniform selection from all five allowed labels has expected accuracy .20. The common 94-case rendered-visibility sensitivity preserves the primary labels and applies identical exclusions to all models. These finite descriptive rankings do not establish model superiority or a causal severity effect across separately generated populations. Detailed uncertainty and error witnesses are in `l1_borderline_findings.md`.

The combined split fixes the same coverage/congestion target pair across all 60 cases. A constant pair response is a perfect design-derived reference. Controlled removal-of-cause simulations support the mechanism construction, but high model exact-set accuracy on this split would not establish discrimination among different cause combinations or general multi-fault diagnosis. Its forthcoming model outputs remain a separate targeted response sensitivity. See `l1_combined_design_limits.json`.

## Preliminary runtime stability evidence (incomplete control roster)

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
