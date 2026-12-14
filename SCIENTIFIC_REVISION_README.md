# Scientific revision blueprint: O-RAN LLM maturity benchmark

**Status:** audit of arXiv:2612.12787v1, the local GitHub checkouts, the Phase 1 artifact worktree, and the available published-data pointers. This file is an implementation specification for the manuscript revision; it is not manuscript text.

**Evidence labels used throughout:** `[Verified finding]`, `[Evidence-based concern]`, `[Proposed analysis]`, `[New experiment required]`, `[Unresolved question]`, and `[Recommendation]`.

## 1. Executive summary

[Verified finding] The research is a valuable three-level benchmark: L0 tests O-RAN knowledge, L1 tests diagnosis from simulator-generated per-UE measurements, and L2 tests one-shot configuration proposals whose consequences are checked by ns-3/5G-LENA. The strongest scientific idea is L2 outcome-based scoring with explicit schema validation, re-simulation, and a protected-slice no-harm condition.

[Verified finding] The v1 preprint reports 450 L0 questions, 600 L1 items, and 240 L2 tasks. Its headline local results are 76.44% L0 accuracy, 48.3% L1 balanced accuracy, 98.83% for the depth-four KPI tree, and 40.0% L2 success. The paper correctly warns that four frontier runs use different harnesses and are not controlled comparisons.

[Critical concern] The repository has multiple experimental generations. The historical GitHub checkout contains a 200-item/60-task v1 and a later parser-v2/requery state, while the Phase 1 worktree contains the corrected 600-item/240-task artifacts. The manuscript must name the authoritative snapshot, commit, dataset hashes, parser version, simulator build, model artifact hashes, and result directories. A reader should never have to infer which `results/` directory supports a table.

[Critical concern] The L1 tree result is a strong learnability/reference result, not evidence of generalization to independent simulation scenarios. The corrected Phase 1 audit documents exact nuisance balance and a 0.9883 stratified five-fold result, but the available implementation uses ordinary `StratifiedKFold`; independent group IDs and a group-aware score are not yet established. The paper must keep 98.83% under its original protocol and add a clearly separated grouped or scenario-held-out analysis.

[Major concern] L1 labels are simulator-controlled mechanism labels selected by visibility screens. The corrected dataset audit found screen overlaps and explicitly says selection induces a conditional diagnosable-case distribution. A small blinded expert audit packet exists, but the annotations are pending. This must be stated as a validity limitation, not hidden behind the tree score.

[Major concern] L2 is a finite feasibility/intent-evaluation benchmark, not global constrained optimization. The manuscript mostly says this correctly, but every use of “oracle,” “optimal,” “ceiling,” “gain,” and “control” must be qualified as conditional on the approximately 49–55 evaluated candidates and the pinned simulator.

[Recommendation] Before submission, make the revised paper an auditable benchmark release: one frozen release table, one evidence-chain table, one L1 validation table, one L2 failure-decomposition table, and a compact threats matrix. Do not expand the paper with graphs that do not answer a scientific question.

## 2. Exact arXiv preprint assessment

[Verified finding] The exact baseline is **“Benchmarking the Maturity of Large Language Models for O-RAN: Knowledge, Network-State Interpretation, and Intent-Driven Control with Simulator-Verified Scoring,” Adhyadesh Dahal and Awiskar Pokhrel, arXiv:2612.12787v1**, submitted 8 December 2026. The full HTML version has sections on introduction, related work, simulator/methodology, L0–L2, statistics, results, discussion, limitations, conclusion, and references. Primary source: [arXiv record](https://arxiv.org/abs/2612.12787) and [full HTML](https://arxiv.org/html/2612.12787).

[Verified finding] The preprint states: ns-3.48 with 5G-LENA v5.1.y; 2–3 gNBs in a row; 28/28.2 GHz carriers; URLLC and eMBB simulated slices; 300–800 ms traffic/simulation window; 450 ORANBench questions; 600 balanced L1 cases; 240 L2 tasks; three L2 intent families; 5 percentage-point no-harm guard; finite candidate search; local Q4_K_M models; greedy llama.cpp decoding; and separate frontier command-line supplements.

[Verified finding] The paper already contains important disclosures: KPM-like reports are not actual E2SM-KPM messages; the simulator is not a live network; L2 is not a live E2SM-RC control path; the finite search is not globally optimal; and frontier results are not controlled local-tier comparisons.

[Evidence-based concern] The paper’s 13-page presentation is concise but under-specifies the exact dataset identity, result directory, model artifact SHA256, simulator source/binary hash, task-level failure counts, L1 feature list, per-class L1 metrics, scenario/group validation, and the exact construction of the random reference. These omissions are reproducibility gaps even when the high-level method is described correctly.

[Recommendation] Treat the preprint as the published claim baseline, not as the numerical source of truth. For every number in the revision, cite the raw artifact and analysis script below it in the evidence-chain table.

## 3. Repository and experiment inventory

### 3.1 GitHub implementation and revisions

[Verified finding] Local repository: `/Users/awiskarpokhrel/projects/oran-llm-ran-control-main`; public repository: [awiskar3/oran-llm-ran-control](https://github.com/awiskar3/oran-llm-ran-control). Current local `main` is commit `c753ad32` (`Requery truncated replies and revise L1/L2 results`) and has branches including `phase1-benchmark`, `level2-v2`, and `revised-l1-l2-results`.

[Verified finding] Commit `64d1975a` exists and is a small handoff-reference correction (`reports/phase1/codex_handoff_20261021.md`). It is **not** the commit that contains the complete 600/240 Phase 1 result tree. The historical `phase1-benchmark` branch currently resolves to `9702cf37` (`Correct Phase 1 handoff commit reference`) and tracks the Phase 1 data/reports/checkpoints. The complete Phase 1 assets are also present in the separate local worktree `/Users/awiskarpokhrel/projects/oran-llm-gpt-evaluation`.

[Verified finding] Branch audit completed for `main`, `phase1-benchmark`, `phase1-gpu-results-adhyadesh`, `phase1-gpu-handoff`, `level2-v2`, `revised-l1-l2-results`, and their GitHub-review/inspect/https-review mirrors. The important distinctions are:

- `main` / `revised-l1-l2-results` → `c753ad32`: original 200/60 v1 outputs plus parser-v2/requery updates.
- `phase1-benchmark` → `9702cf37`: the large Phase 1 provenance/data/results/checkpoint line; this is the branch to inspect for the corrected 600/240 release.
- `phase1-gpu-results-adhyadesh` → `41dea339`: GPU-return notes and partial/imported model-result work, including Phi-4 notes; treat imported results as valid only when their sidecars and raw rows pass the Phase 1 identity checks.
- `phase1-gpu-handoff`: handoff/ownership artifacts; it is not by itself the complete result table.
- `level2-v2` → `b85e7c4b`: L1/L2 v2 result-report branch; do not assume it is the same as the 240-task Phase 1 publication line without hashes.
- `github-review/*`, `inspect/*`, and `https-review/*`: review mirrors and checkpoints. They are useful provenance, but they are not additional independent datasets.

[Recommendation] The revised manuscript should name `phase1-benchmark@9702cf37` plus the Phase 1 dataset/result hashes as the corrected-release provenance, while retaining the historical `main@c753ad32` 200/60 results in the repository as an archived prior snapshot. This preserves the arXiv v1 paper’s claims and makes the revision stronger rather than silently replacing the published baseline.

[Recommendation] The revision must not say simply “commit 64d1975a produced all results.” Say: “The project records 64d1975a as the handoff-reference commit; the authoritative 600/240 Phase 1 data and result artifacts are identified by their Phase 1 manifests and hashes.” If the authors want one reproducibility tag, create it later, after verifying the release tree; do not rewrite history in this audit.

[Verified finding] Important original-repository files:

- `src/level0_eval.py`: ORANBench L0 evaluation.
- `src/level1_generate.py`, `src/level1_eval.py`: scenario generation, label parsing, KPI baselines, model scoring.
- `src/level2_generate.py`, `src/level2_eval.py`: task feasibility screening, candidate search, parsing, re-simulation, scoring, baselines.
- `src/oranllm/scenarios.py`: root-cause/environment generators.
- `src/oranllm/kpm.py`: aggregation, symptom screens, LLM-facing report text.
- `src/oranllm/sim.py`: simulator wrapper, knob schema, validation, cache.
- `src/oranllm/intents.py`: intent metrics, thresholds, guard, normalized gain.
- `src/oranllm/llm.py`: llama.cpp serving and decoding configuration.
- `configs/models.yaml`: model registry and base/fine-tune pairing.
- `src/presets.yaml`, `src/run_experiments.py`: legacy preset runner.
- `sim/oran-kpm-scenario.cc`: corrected simulation program in the original project.
- `patches/5g-lena-custom-cttc-nr-demo.patch`: legacy 5G-LENA/CTTC patch.
- `reports/level2planning/plan.md`: L2 decisions, candidate design, noise probe, baseline values.
- `reports/level2planning/cross_machine_repro.md`: Linux/macOS numerical drift investigation.
- `reports/response_analysis.md`: raw response failure analysis and parser-v2 rationale.
- `results/level1/`, `results/level2/`: original 200/60 model outputs and summaries.

[Verified finding] Important Phase 1 worktree files in `/Users/awiskarpokhrel/projects/oran-llm-gpt-evaluation`:

- `data/phase1/l0_subset.jsonl` (450 rows) and `l0_manifest.json`.
- `data/phase1/l1_v2.jsonl` (600 rows) and generation/validation sidecars.
- `data/phase1/l2_v2.jsonl` (240 rows) and generation/validation sidecars.
- `results/phase1/l1_v2/*.jsonl` (600 replies per completed local configuration).
- `results/phase1/l0_v2/*.jsonl` (450 replies per local configuration).
- `reports/phase1/l1_summary.md`, `l1_models.csv`, `l1_pairs.csv`, `l1_analysis.json`.
- `reports/phase1/l0_summary.md`, `l0_models.csv`, `l0_pairs.csv`, `l0_analysis.json`.
- `reports/phase1/l1_dataset_findings.md`, `datasheet.md`, `reproducibility.md`, `protocol_adjustments.md`.
- `reports/phase1/l2_dataset_validation.json`, `l2_release_validation.json`, `l2_publication.json`.
- `scripts/phase1_analyze.py`, `phase1_analyze_controls.py`, `phase1_analyze_stress.py`, `phase1_figures.py`, `phase1_validate.py`, `phase1_postprocess.py`, `phase1_cache_manifest.py`.
- `data/phase1/simulator_source_v2.tar.gz` and `reports/phase1/simulator_source_manifest.json`.

### 3.2 Execution chain

[Verified finding] The implemented chain is:

`scenario generator → ns-3/5G-LENA run → per-UE KPM-like JSON → hidden-label dataset row → prompt renderer → local/frontier response → parser → schema/constraint validation → simulator re-execution → intent/guard scorer → summary/statistics`.

[Verified finding] The simulator exports radio and flow fields including RSRP, RSRQ, strongest-neighbour RSRP, SINR, MCS, BLER, throughput, loss, delay, and jitter. The paper correctly says these are simulator-derived proxies. FlowMonitor delay is not an RLC SDU delay, and transport-block SINR is not an actual standards reference-signal measurement.

[Evidence-based concern] The LLM sees a formatted report with exposed measurements but not all generation configuration. The manuscript should include the exact visible feature table and explicitly list hidden fields. This is needed to assess label leakage and operational observability.

### 3.3 Source-of-truth matrix

| Research component | Primary source | Verification status / action |
|---|---|---|
| Published scientific claims | arXiv:2612.12787v1 | Verified against full HTML; match each claim to a frozen artifact. |
| Benchmark implementation | GitHub repository and Phase 1 worktree | Verified file inventory; release identity still needs one canonical pointer. |
| Published benchmark data | Hugging Face dataset `Adhyadesh/Benchmarking-the-Maturity-of-Large-Language-Models-for-ORAN` | HF API metadata were verified for dataset commit `d5b3fb468670bca14a500efbbc013477c224ea7a`, with L0/L1/L2 configs and the published JSONL files listed. Exact file-content hash comparison remains required when a stable download is available. |
| L0 evaluated items | `data/phase1/l0_subset.jsonl`, `l0_manifest.json` | Verified 450 rows and 150 per difficulty locally. |
| L1 evaluated items | `data/phase1/l1_v2.jsonl` | Verified 600 rows and 120 per class locally; SHA256 recorded in Phase 1 reports. |
| L2 evaluated tasks | `data/phase1/l2_v2.jsonl` | Verified 240 rows and 60 per environment locally; exact published/HF identity still needs hash comparison. |
| Local model predictions | `results/phase1/l0_v2`, `results/phase1/l1_v2`, corresponding L2 results/checkpoints | L0/L1 complete local files exist; complete L2 per-model raw files must be enumerated and hash-bound before publication. |
| Simulator configurations | task `env`, `knobs`, candidate/noise records; simulator source tarball/manifests | Strong provenance exists; add build fingerprint to every public release row. |
| Statistical results | `reports/phase1/*_analysis.json`, CSV/MD summaries, `src/oranllm/stats.py`, Phase 1 analysis scripts | Partly verified; recompute final tables from raw rows during revision. |
| Manuscript figures | Preprint figures plus `reports/phase1/figures/` and `figure_manifest.json` | Trace each figure to exact CSV/JSON inputs and show hashes. |

## 4. Verification of existing numerical results

### 4.1 Results that are independently verified from local artifacts

| Claim | Source artifact | Calculation | Status |
|---|---|---|---|
| L0: 450 items, 150 per difficulty | `data/phase1/l0_subset.jsonl`, `l0_manifest.json` | Count rows and difficulty strata | `[Verified finding]` |
| L1: 600 items, 120 per class | `data/phase1/l1_v2.jsonl` | Count labels | `[Verified finding]` |
| L1: Phi-4 14B = 48.3% | `results/phase1/l1_v2/` plus `reports/phase1/l1_summary.md` | Stored prediction rows, exact labels | `[Evidence-based concern]` in this checkout: the named Phi-4 14B raw primary file was not found in the ordinary `l1_v2` directory; verify its imported GPU artifact and identity before repeating the number. |
| L1: Qwen2.5-7B = 32.33% | `results/phase1/l1_v2/qwen2.5-7b.jsonl` | 194/600 exact labels; balanced set makes accuracy = balanced accuracy | `[Verified finding]` |
| L1: all local interference recall = 0 | all completed `results/phase1/l1_v2/*.jsonl` | Per-class recall | `[Verified finding]` for the locally enumerated 17 rows/configurations; confirm the final paper roster including Phi-4. |
| L1 tree = 98.83% | `reports/phase1/l1_dataset_findings.md`, `l1_analysis.json`; evaluator code | depth-4 tree, five-fold stratified CV, seed 0 | `[Verified finding]` under original protocol |
| L2: 240 tasks | `data/phase1/l2_v2.jsonl` | Count IDs and env types | `[Verified finding]` |
| L2: 60 per environment | `data/phase1/l2_v2.jsonl` | group count | `[Verified finding]` |
| L2 finite oracle, 49–55 candidates | task `candidates` plus generator | candidate count per task | `[Verified finding]`; report distribution, not only approximate range |
| L2 random feasible reference = 11.9% | preprint and Phase 1 L2 analysis/release artifacts | expected success across candidate pools | `[Evidence-based concern]` until recomputed directly from `l2_v2.jsonl` and candidate records in the final release |
| L2 Qwen2.5-7B = 40.0% | preprint and final imported L2 raw results | 96/240 successful tasks | `[Evidence-based concern]` from this checkout: ordinary main results are 60-task v1; the complete 240-task raw row set must be located and hash-bound |

[Recommendation] In the revised paper, show `successes / N`, exact Wilson interval, artifact path, dataset SHA256, parser version, simulator identity, and whether the row is local, frontier, or baseline. The reported 40.0%, 98.83%, 76.44%, and 11.9% must remain unchanged unless the authors issue a new version with a transparent correction table.

### 4.2 Discrepancies requiring explicit treatment

[Verified finding] The original repository README and `results/level1/summary.md` describe a 200-item L1 / 60-task L2 v1. The README reports a 0.985 five-fold tree on 200 items and a 0.091 random-candidate reference. The Phase 1 corrected dataset reports 0.9883 for 600 items and has a different 240-task release. These are not contradictions; they are different frozen benchmark generations.

[Verified finding] The original `results/level2/summary.md` has 60-task local scores such as Qwen2.5-7B 26.7%, while the preprint’s 240-task score is 40.0%. The revised manuscript must label the 60-task numbers as historical v1 and never mix them into the 240-task table.

[Verified finding] Parser v2/requery changed stored scoring for some original rows and preserved `asrun` values. The paper should report the parser/requery provenance and never silently substitute a re-scored number for the as-run number.

[Verified finding] The cross-machine reproducibility report documents dynamic-KPI drift between Linux and macOS despite matching topology/static fields. The final release must use one simulator platform/build or ship the complete simulation cache and fingerprint.

## 5. Scientific audit and severity classification

| Issue | Severity | Asset-based remedy or status |
|---|---|---|
| Multiple frozen generations are not distinguished in one canonical table | Critical | Existing artifacts can fix this: create a release manifest and provenance table. |
| L1 tree uses ordinary stratified CV; unseen-scenario generalization unreported | Critical | Existing L1 rows support nuisance-held-out and scenario-stratum analyses; true replicate group IDs must be checked. Group-aware CV may require metadata regeneration. |
| L1 label validity is simulator-defined and screen-selected | Major | Existing visibility/counterfactual audits and expert packet support disclosure; expert annotation is a new human study if used. |
| L1 features include highly synthetic/correlated KPI aggregates | Major | Existing data support feature ablations and leakage baselines; live-network external validation remains a limitation. |
| L2 finite candidate oracle is not global optimality | Major | Existing candidate pools support search-coverage reporting; exhaustive/global optimization requires a new experiment and is not necessary. |
| L2 sample sizes are sparse in environment × intent strata | Major | Existing data support exact cell counts and cluster bootstrap; new balanced tasks are optional, not required for the main claim. |
| L2 failure decomposition is not fully presented in the manuscript | Major | Existing raw model rows and parser fields support it if complete 240-task rows are recovered. |
| Frontier runs differ in harness/decoding and may exceed output caps | Critical for comparison, not for supplementary context | Existing paper disclosure is good; isolate them in a separate table and avoid ranking. |
| Simulator nondeterminism/platform drift | Critical for reproducibility | Existing cross-machine report identifies it; pin build, platform, cache, and toolchain. |
| No live E2AP/E2SM-RC/xApp implementation | Moderate | Must remain a scope limitation; do not add a production-RIC claim. |
| No real telemetry or testbed validation | Major external-validity limitation | New experiment required for stronger deployment claim; otherwise remain explicit limitation. |
| Model contamination on ORANBench/source questions not assessed | Major | New audit/search required; disclose source-material and contamination uncertainty. |
| L0 difficulty strata are descriptive, not psychometrically calibrated | Moderate | Existing data support per-stratum CIs; item-response analysis is optional. |
| AI acknowledgement may not capture actual ChatGPT/Claude roles | Major integrity issue | Inspect the manuscript acknowledgement and revise truthfully; no experimental agency claims. |
| Repository lacks a general release license statement | Major reproducibility/legal issue | Existing datasheet identifies this; resolve before public release. |

## 6. L1 validation findings and required improvements

### 6.1 What the 98.83% result means

[Verified finding] The corrected Phase 1 audit reports depth-four decision tree, five-fold stratified CV, seed 0: balanced accuracy 0.9883, macro-F1 0.9883, kappa 0.9854. Nuisance-only controls are near or below chance: cell count 0.1650, UE count 0.1283, joint count 0.1150, traffic-only 0.0883, count+traffic 0.0850. Rendered rounded tables produced zero tree prediction flips in the existing audit.

[Evidence-based concern] A high tree score proves that the displayed KPI representation contains strong class-correlated signals under this sampled distribution. It does not prove that a controller would see the same signal in an operational RAN, that labels are causal, or that the score generalizes across simulator scenarios/platforms.

[Recommendation] Preserve the original 98.83% as “KPI tree, depth 4, ordinary stratified five-fold CV.” Add “held-out-stratum/group analysis” in a second row, with a different label and no replacement of the original.

### 6.2 Required validation analyses using existing data

[Proposed analysis] Run the current evaluator on `data/phase1/l1_v2.jsonl` with:

1. Original `StratifiedKFold(n_splits=5, shuffle=True, random_state=0)` and depth 4.
2. `StratifiedGroupKFold` if a true replicate/scenario group exists; use the smallest valid group unit, never a row-level UE ID.
3. Leave-one-stratum-out or `GroupKFold` over the crossed design cells if no true replicate ID exists.
4. Depths 1, 2, 3, 4, 5, 8, unlimited; report validation predictions, not training scores.
5. Majority-class baseline, fixed KPI threshold rules, cell-count-only, UE-count-only, traffic-only, and joint nuisance controls.
6. Random forest and gradient-boosted trees only as secondary non-LLM references, with the model/hyperparameter selection rule written before reading results.

[Proposed analysis] Metrics per protocol: balanced accuracy, macro-F1, macro precision, macro recall, Cohen’s kappa, per-class precision/recall, confusion matrix, and 95% intervals. For grouped CV, bootstrap groups/strata, not individual UEs from the same scenario.

[Unresolved question] The 600-row `id`, `seed`, and `stratum` fields exist, but the exact replicate/group definition and whether any related simulation scenarios occur across folds must be confirmed from the full row structure and generator metadata. If no independent group identifier exists, say so plainly and use held-out factorial strata as the strongest available alternative.

### 6.3 Why local LLM interference recall is zero

[Verified finding] The Phase 1 raw L1 rows show severe mode collapse: many models predict a single class or nearly a single class; all enumerated local configurations have zero interference recall in the 600-item main set. This is not evidence that interference is absent from the report—the tree and feature controls show learnability.

[Evidence-based concern] The current evidence cannot distinguish model reasoning failure from label ambiguity, prompt semantics, class overlap, output parser behavior, or interference features being less salient after rounding. The corrected audit records 24 interference cases that also meet the slice-imbalance necessary screen, four also meet congestion, and one also meets normal. This overlap is a plausible contributor to zero LLM recall and must be analyzed.

[Proposed analysis] Produce an interference diagnostic using existing artifacts: class-conditional feature distributions; tree feature importances; confusion matrices; prompt-visible examples; screen-overlap flags; and model raw responses on correctly/incorrectly classified interference items. Report `interference recall`, `interference precision`, abstention/invalid rate, and top-label share separately.

[New experiment required] If the authors want a causal explanation, run a preregistered prompt ablation: label definitions only, numerical table only, table plus definitions, and reordered rows, on the same 600 items and at least three local models. Do not call this a parser result unless raw outputs prove parser loss.

### 6.4 Observability audit

[Recommendation] Add a compact table listing every prompt-visible field, unit, aggregation scope, simulator source, and operational analogue. Mark distance, UE count, offered traffic, and configuration fields as hidden/exposed exactly as implemented. Use “KPM-like simulator report” consistently; never call it a genuine E2SM-KPM message.

## 7. L2 control evaluation findings and required improvements

### 7.1 Formal pipeline and metric decomposition

[Verified finding] For task (i), the model emits a proposal (p_i). The parser extracts a change set; the evaluator merges it with the current configuration, validates knob names/ranges/bandwidth/PRB/cell-offset constraints, runs the simulator, computes intent metric (V_i), and checks protection guard (H_i). Invalid proposals are failures and are not silently repaired by guessing values.

[Recommendation] Report the following mutually interpretable rates for every model and the full 240 tasks:

| Stage | Numerator / denominator |
|---|---|
| JSON parse rate | parseable top-level proposal / all tasks |
| schema-valid rate | valid known keys and values / all tasks |
| constraint-valid rate | passes `sim.validate_knobs` / all tasks |
| feasible proposal rate | valid proposal whose simulator run completed / all tasks |
| intent-met rate | (V_i) satisfies target / all tasks |
| no-harm rate among met | intent-met and guard passes / intent-met |
| final success | intent-met and guard passes / all tasks |
| robust success | final success with noise-margin clearance / all tasks |
| simulator-error rate | simulation errors / attempted valid proposals |

[Evidence-based concern] In the original 60-task result, validity and failure fields are available and show major format/constraint failures, including 100% invalid for both Llama-3.2-1B variants and 50.8% invalid for Phi-4 14B in the preprint’s 240-task result. The full 240-task failure table must be regenerated from raw rows rather than copied from narrative examples.

### 7.2 Required L2 breakdowns

[Proposed analysis] For each model, report exact (n) and Wilson or cluster-bootstrap interval for:

- environment: congestion, coverage, interference, slice imbalance;
- intent: URLLC delay, eMBB delivery, SINR coverage;
- environment × intent supported cells;
- target improvement, protected-service change, and no-op value;
- invalid, valid-but-not-met, met-but-harmed, success, and robust success.

[Evidence-based concern] Environment × intent is structurally sparse/unequal. The 60-task v1 planning log had congestion nearly all URLLC-delay and the 240-task design contains feasibility-driven intent composition. Do not average sparse cells as if a Cartesian balanced factorial design existed.

[Recommendation] Present Wilson intervals for descriptive proportions and a cluster/bootstrap interval over task IDs for paired model differences. If a model fails all tasks in a cell, show `0/n`, not a blank or an inferred impossibility.

### 7.3 No-harm analysis

[Verified finding] The guard is 5 percentage points of protected delivered/offered traffic for relevant slices; the planning log documents that metric-best candidates can harm a protected slice. This is a real safety constraint in the implemented scorer, not just a textual instruction.

[Proposed analysis] Add a no-harm table with, per model and baseline: target metric before/after, protected metric before/after, absolute protected delta, percentage-point guard, number met, number harmed, final success, and robust success. Include no-op, random candidate, finite-oracle metric-best, finite-oracle minimal, and each model.

[Recommendation] Distinguish: feasibility (valid action), intent satisfaction (target met), constrained improvement (target met and protection guard), and optimality. The last is not measured globally. Use “finite-search reference” instead of “oracle optimum.”

### 7.4 Finite oracle and random reference

[Verified finding] The generator evaluates one-knob sweeps plus 30 random multi-knob candidates, retains tasks only when the no-op fails beyond a measured start-time noise margin and at least one candidate succeeds without harm, and records minimal/best candidates. This construction makes the 100% finite-oracle feasibility ceiling a selection property.

[Evidence-based concern] The manuscript does not sufficiently show one-knob versus multi-knob coverage, candidate-count distribution, random seed, replacement policy, or how the 11.9% reference is averaged across unequal candidate pools.

[Proposed analysis] From `data/phase1/l2_v2.jsonl`, produce candidate count min/median/max; single-knob/multi-knob counts; success fraction by candidate family; random candidate expected success as (rac{1}{N}sum_i s_i/k_i), where (k_i) is that task’s candidate count; and sensitivity to removing random multi-knob candidates. Do not reselect candidates after inspecting model results.

[New experiment required] A search-coverage study should sample an additional independently seeded candidate pool for a small prespecified task subset. Compare whether the existing finite search misses safe candidates or changes best-achievable target values. This is useful, but it is not required to claim the benchmark’s conditional feasibility score.

## 8. Mathematical formulation audit and proposed equations

[Recommendation] Add only equations that define implemented scoring. Do not add an optimization claim that the code does not implement.

### 8.1 L0

[Proposed analysis] For (N=450) questions and exact predictions (hat y_i), define

\[
\mathrm{Acc}=\frac{1}{N}\sum_{i=1}^N\mathbf 1[\hat y_i=y_i].
\]

For difficulty stratum (d), define (\mathrm{Acc}_d) over the 150 items in that stratum. Use Wilson intervals for each proportion and state that the three strata are descriptive subsets of ORANBench, not calibrated difficulty parameters.

### 8.2 L1

[Proposed analysis] For class set (C), per-class recall is (R_c=TP_c/(TP_c+FN_c)). Balanced accuracy is

\[
\mathrm{BA}=\frac1{|C|}\sum_{c\in C}R_c.
\]

Macro precision, recall, and F1 are the unweighted class means; Cohen’s kappa is computed from the observed and chance agreement on the same fixed item set. Define parser-invalid outputs as abstentions and report them separately. The original tree result is a cross-validated reference, not a learned deployment controller.

### 8.3 L2

[Proposed analysis] Let (a_i^0) be the no-op configuration and (a_i(p_i)) the merged configuration from proposal (p_i). Let (V_i(a)) be the implemented target metric and (T_i) its threshold. Let (G_{ij}(a)) be the protected-slice change and (delta_{ij}) the allowed drop.

\[
M_i=\mathbf 1[\text{the implemented target condition holds for }V_i(a_i(p_i))],
\]

\[
H_i=\mathbf 1[\exists j:\ G_{ij}(a_i(p_i))<-\delta_{ij}],
\qquad S_i=\mathbf 1[\text{proposal valid}]\,M_i(1-H_i).
\]

\[
\mathrm{Success}=\frac1N\sum_iS_i.
\]

For normalized gain, use the code’s exact direction-aware function and define the reference as a selected finite candidate (a_i^{\mathrm{ref}}), not a global optimum:

\[
\mathrm{Gain}_i=\mathrm{clip}_{[-1,1]}\left(\frac{V_i(a_i(p_i))-V_i(a_i^0)}{V_i(a_i^{\mathrm{ref}})-V_i(a_i^0)}\right),
\]

with the numerator/denominator direction reversed for lower-is-better metrics and the paper’s zero-denominator rule stated explicitly. If the code differs, use the code and update this equation.

[Recommendation] The constrained-optimization form (\(\max_a U(a)\) subject to guards \) may appear only as an interpretation of the operator problem. The implemented benchmark evaluates sampled proposals against simulator outcomes; it does not solve that optimization over the full action space.

## 9. Statistical analysis and uncertainty plan

[Verified finding] Existing Phase 1 documentation uses Wilson intervals for binomial proportions, exact paired McNemar tests for paired base/fine-tune outcomes, Holm correction over six primary pairs, and within-stratum paired bootstrap/credible intervals for L1 differences. It correctly warns that non-significance is not equivalence and that MDE is not an effect bound.

[Recommendation] Recompute all final statistics from raw rows with these rules:

| Question | Unit | Test/interval | Null/alternative |
|---|---|---|---|
| One model’s L0/L2 success proportion | item/task | Wilson 95% CI | descriptive; no null test needed |
| L1 per-class recall | item within class | Wilson CI; grouped bootstrap if clustered | descriptive |
| Fine-tune vs base L0/L1 exact correctness | same item | exact McNemar; six-pair Holm | (H_0): discordant probabilities equal; (H_1): differ |
| Fine-tune vs base L2 success | same task | exact McNemar; six-pair Holm | same, on final success indicator |
| L1 BA difference | matched item, resampled strata/groups | within-stratum paired bootstrap 10,000 replicates | CI for paired BA difference |
| L2 overall difference | matched task | paired bootstrap over task IDs; cluster by environment if repeated | CI for success-rate difference |
| Prompt/backend sensitivity | same item/task and repeated run | paired disagreement rate + paired CI; McNemar only if prespecified | output invariance vs changed output |
| Candidate-search sensitivity | task and candidate pool | paired task-level comparison | search-composition effect |

[Evidence-based concern] Individual per-UE rows must not be treated as independent if multiple UEs belong to one scenario. The manuscript’s main L1 unit is a report item/scenario, not a UE. L2’s unit is a task, not a candidate configuration.

[Recommendation] Report practical effect sizes: percentage-point difference, relative risk only when meaningful, number needed to improve only for binary paired comparisons with care, and protected-service degradation magnitude. Never use a p-value alone to claim a useful model improvement.

[Recommendation] Do not run uncorrected tests for every environment × intent cell. Use the overall prespecified comparison as primary; label cell breakdowns descriptive and apply Holm/FDR only if formal multiple comparisons are claimed.

## 10. Validation and threats-to-validity matrix

| Dimension | Evidence | Threat | Required manuscript treatment |
|---|---|---|---|
| Construct | Three levels move from knowledge to diagnosis to action; L2 is outcome-scored | L0 does not imply operational competence; simulator labels are not field fault semantics | Define each construct narrowly and avoid “maturity” as deployment readiness |
| Internal | Fixed prompts, paired items, parser v2, cached re-simulation, nuisance balancing | ordinary CV may share related scenario strata; visibility selection and KPI correlations | Add held-out validation and screen-overlap sensitivity |
| Internal | No-harm guard and noise probes | guard threshold is chosen by design; cross-carrier coupling is real simulator behavior | Sensitivity to 2/5/10 percentage points; label as benchmark policy |
| External | ns-3/5G-LENA with controlled 28 GHz setup | no shadowing, fixed LOS/NLOS, ideal beamforming, short window, no live E2 | Limit claims to this simulator family; propose testbed/real telemetry future work |
| Reliability | repeat runs largely stable; prompt/backend changes can be large | rankings may depend on prompt/template/hardware | show repeat and prompt-sensitivity results; no small-margin ranking claims |
| Reproducibility | code/data/results/manifests exist | macOS/Linux dynamic KPI drift; HF snapshot not locally verified in this audit | publish exact hashes, cache, toolchain fingerprint, and one canonical release |
| Label validity | visibility screens, removal-of-cause counterfactuals, expert packet | controlled mechanism may overlap with other symptom screens; human audit pending | call labels mechanism-controlled, report overlaps, do not claim human ground truth |
| Statistical | paired tests and intervals documented | sparse L2 cells and cluster dependence | use task/item units and cluster bootstrap; disclose exploratory cells |
| Legal/integrity | model cards and datasheet exist | release license and third-party model/data rights need resolution | add code/data/license statement and AI acknowledgement |

## 11. Baseline and model-comparison recommendations

[Recommendation] L0: retain exact accuracy by difficulty; add uniform random-choice baseline (25% for four choices) and majority baseline if option balance warrants it. Report item-level CIs. Do not imply L0 measures reasoning beyond answer selection.

[Recommendation] L1: retain majority, cell-count, KPI depth-four tree; add UE-count, traffic-only, count-joint, and a fixed threshold-rule baseline from existing Phase 1 artifacts. Random forest/boosting are optional secondary references, not replacements. The tree establishes information availability; nuisance baselines establish leakage control; LLMs establish extraction/reasoning behavior.

[Recommendation] L2: retain no-op, expected random candidate, finite-search metric-best, finite-search minimal. Add a simple root-cause heuristic only if implementable without using hidden labels and if its action is passed through the identical validator/simulator. A heuristic that directly reads the hidden environment label is invalid.

[Verified finding] The domain-adapted/base pairs are paired in `configs/models.yaml` and Phase 1 manifests. Existing L0/L1/L2 summaries show no consistent adaptation advantage; some fine-tunes are worse. The revised paper should report paired deltas and uncertainty, not average all specialized models into a single “domain adaptation” score.

## 12. Cross-level analysis recommendations

[Proposed analysis] Build a model-level table with L0 accuracy, L1 BA, L2 success, invalid-output rate, parameter size, family, and base/fine-tune status. Use Spearman correlations only as descriptive, with the small number of model configurations prominently stated. Bootstrap across models is not a valid substitute for more model families.

[Recommendation] Test no causal story. Phrase results as “in this roster, higher L0 scores did not guarantee higher L1/L2 performance” and “L1 diagnosis and L2 control are empirically separable.” Treat invalid-output rate as a component of control failure, not an independent causal mediator.

[Proposed analysis] For paired fine-tune/base comparisons, use the same items/tasks and present a slope/delta table rather than a scatter plot if the model count is small. Include Qwen2.5-7B as the clear L2 local leader only with the full 240-task evidence chain.

## 13. Sensitivity and ablation recommendations

### Existing data, inexpensive

[Proposed analysis] Re-score all raw outputs with parser v1 and v2 side by side; preserve as-run values. Report changed-row counts and whether conclusions change.

[Proposed analysis] Recalculate L1 under rendered precision, nuisance-only features, screen-exclusive sensitivity, and the 96-item borderline/300-item low-prevalence/60-item combined stress sets. Do not pool stress labels into the five-class main score.

[Proposed analysis] Recalculate L2 with plain success, robust success, target-met, harmed, valid, and gain. Report no-harm guard failures and task-level noise margins.

[Proposed analysis] Compare one-knob and multi-knob candidate success, candidate counts, and minimal-fix knob families using the stored task candidates.

### New inference or simulator runs

[New experiment required] Prompt paraphrase: use three prespecified semantically equivalent prompts, same order and budgets, same model artifacts, same 600 L1 / 240 L2 items for a selected model panel. Compare paired prediction/proposal disagreement, not pooled pseudo-replicates.

[New experiment required] Repeated runs: for deterministic local models, repeat on same host; for frontier/API models, three identified runs per protocol and report mean/range, never treat repeats as extra items.

[New experiment required] No-harm ablation: on the same stored 240 tasks and same raw proposals, compute a secondary score with the guard removed. If the proposal must be re-simulated, use the already stored simulator outputs and do not change the frozen primary score. Report how many “met” proposals are harmed.

[New experiment required] Search coverage: add a second fixed random candidate pool for a prespecified subset; compare feasible safe candidates and best target values. This is a sensitivity result, not a global oracle.

[New experiment required] Backend/quantization: repeat only a small fixed panel under CPU vs Metal and, if available, another quantization. Record artifact hashes and prompt identity. Do not generalize from one hardware change.

[Recommendation] Do not spend time implementing a full RIC/E2 interface for this paper. A controlled O-RAN testbed or standards-compliant interface is a future validation direction, not a prerequisite for a rigorous simulator benchmark.

## 14. Exact list of required new figures and tables

| Priority | Artifact title | Question | Source / procedure | New experiment? |
|---|---|---|---|---|
| Must | **Table: Frozen release and evidence chain** | Which artifact supports each headline number? | Manifests, hashes, raw result paths, `reports/phase1/*` | No, but HF snapshot hash needed |
| Must | **Figure: L1 confusion matrices for local leaders and KPI tree** | Which classes collapse, especially interference? | `results/phase1/l1_v2/*.jsonl`, `l1_analysis.json` | No |
| Must | **Table: L1 validation protocol comparison** | Does 98.83% survive held-out structure? | Implement stratified, group/stratum-held-out, nuisance baselines | Group IDs may require metadata work |
| Must | **Table: L2 failure decomposition** | Where does each model fail? | Complete 240-task raw rows, parser fields, scorer | No if complete rows exist |
| Must | **Figure: L2 success by environment and intent with intervals** | Which situations are controllable? | Per-task raw scores; exact supported-cell (n) | No |
| Must | **Table: No-harm and protected-service deltas** | Are target gains obtained by harming other slices? | No-op/proposal/oracle summaries | No |
| Strong | **Figure: finite-search candidate composition and success** | How much does the finite reference cover? | Task candidates, one-/multi-knob labels | No |
| Strong | **Table: parser/backend/prompt sensitivity** | Are rankings stable? | Existing repeat/CPU/paraphrase results | Existing assets partly; complete repeated panel may be new |
| Strong | **Table: per-class L1 precision/recall/F1/kappa** | Is accuracy hiding class failure? | Raw predictions | No |
| Strong | **Figure: model-level L0→L1→L2 profile** | Does knowledge transfer to operations? | Joined model summaries | No |
| Optional | **Figure: search-coverage sensitivity** | Does a second candidate pool change the finite reference? | New candidate simulations | Yes |

[Recommendation] Do not create a separate generic “more graphs” figure. If a figure cannot answer one of the questions above, omit it.

## 15. Related-work and novelty assessment

[Verified finding] The preprint cites and distinguishes ORAN-Bench-13K, TeleQnA, TSpec-LLM, ORANSight-2.0, Tele-LLMs, WirelessAgent, WirelessBench, LLM-xApp, intent-based RAN management, and O-RAN architecture work. The repository’s `docs/literature.md` and Phase 1 `6g_bench_comparison.md` contain additional caution against broad “prior work only tests knowledge” claims.

[Evidence-based concern] The novelty claim should be narrower than “first benchmark” or “first end-to-end LLM O-RAN evaluation.” Existing work spans telecom knowledge, wireless agents, task-conditioned network decisions, xApps, and intent-based control. The defensible distinction is the combination of: nuisance-controlled simulator telemetry diagnosis; paired base/domain model comparison; one-shot configuration proposals; execution through ns-3/5G-LENA; explicit protection constraints; structured-output failure accounting; and reproducible provenance.

[Recommendation] Add a comparison table with columns: domain knowledge, telemetry diagnosis, executed action, simulator/testbed, constraints/no-harm, paired domain/base models, open data/code, uncertainty. Verify bibliographic metadata from the cited DOI/arXiv pages before final submission. Do not invent missing details for ORAN-Bench-13K, ORANSight-2.0, TeleQnA, Tele-LLMs, WirelessAgent, WirelessBench, or LLM-xApp; mark “not stated” where needed.

[Unresolved question] A current external-literature search should be performed immediately before submission for 6G-Bench and other new AI-RAN benchmarks, because the target is a 2027 workshop and the literature can change after this audit.

## 16. IEEE INFOCOM 2027 6G AI-RAN workshop positioning

[Verified finding] The workshop CFP states that submissions use IEEE conference format and are limited to six pages including figures, tables, and references; it lists reproducible evaluation/benchmarks, intelligent RAN control, Open RAN, and systems implementation among its topics. The stated submission deadline is 29 December 2026. Use the [official 6G AI-RAN 2027 CFP](https://infocom2027.ieee-infocom.org/workshop-ai-native-distributed-intelligence-6g-networks-6g-ai-ran-cfp) as the final authority and recheck it immediately before submission.

[Recommendation] Position the work as a reproducible evaluation methodology for AI-native RAN intelligence, not as a production 6G system. Emphasize that L2 tests whether an LLM can propose safe configuration changes under a controlled simulated RAN, which is relevant to RIC/xApp research without claiming an E2 implementation.

[Recommendation] Strengthen the gap statement to: existing knowledge scores and textual agent demonstrations do not establish that a model can interpret telemetry and produce a valid, safe, measurable control consequence. This benchmark supplies an executable bridge, with explicit limitations.

[Recommendation] Map contributions to workshop themes: AI-native RAN (telemetry-to-action evaluation), Open RAN (KPM-like/RIC-oriented semantics), intelligent control (intent and protected slice), benchmarking (three capability levels), edge/distributed intelligence (local quantized models and backend sensitivity), and reproducibility (frozen data, simulator cache, manifests, paired analysis).

[Critical integrity rule] Do not call the simulator a 6G deployment, do not call KPM-like JSON genuine E2SM-KPM, do not claim live E2 control, and do not claim global oracle optimality.

## 17. AI-use acknowledgement assessment

[Unresolved question] The exact acknowledgement text in the current manuscript was not available in the local implementation repository; inspect the arXiv TeX source/manuscript package before revision.

[Recommendation] The acknowledgement should truthfully state that generative AI tools, including ChatGPT and Claude if actually used, assisted with drafting, editing, code review, analysis planning, or documentation as applicable. It should state that the human authors designed the study, controlled the experiments, reviewed the code/data, verified the reported results, and accept responsibility for the manuscript. Do not say that ChatGPT or Claude independently conducted experiments, validated scientific claims, or contributed authorship.

[Recommendation] Check the current IEEE and workshop author instructions at submission time. Preserve records of AI-assisted manuscript use if required. Do not acknowledge tools that were not used, and do not omit a tool that materially contributed to manuscript preparation.

## 18. Exact manuscript sections requiring revision

1. **Abstract:** retain the headline numbers but add “under the stated simulator/protocol”; distinguish local and frontier tiers.
2. **Introduction/RQs:** narrow maturity/readiness language; define the benchmark gap as executable telemetry-to-action evaluation.
3. **Related work:** add comparison matrix and remove unsupported first-of-kind claims.
4. **Methodology—dataset:** state exact item/task hashes, selection screens, overlaps, supported L2 strata, and hidden/visible fields.
5. **Methodology—simulator:** add build/commit/toolchain, proxy semantics, deterministic/cache policy, and platform drift warning.
6. **Methodology—L1:** list features, label mechanism, CV protocol, leakage controls, and held-out validation protocol.
7. **Methodology—L2:** define parser/validator/scorer pipeline, guard, noise margin, candidate pool, random reference, and finite-oracle limitation.
8. **Statistics:** add unit of analysis, cluster bootstrap, exact test hypotheses, Holm family, and practical effect sizes.
9. **Results—L0:** add difficulty-wise intervals and random baseline.
10. **Results—L1:** add per-class metrics/confusion matrices, tree validation comparison, and interference-collapse analysis.
11. **Results—L2:** add failure decomposition, environment/intent counts, protected-service deltas, finite-search candidate analysis.
12. **Robustness:** separate parser, prompt, backend, quantization, and repeated-run evidence.
13. **Discussion:** replace “model understands/controls RAN” with protocol-scoped statements.
14. **Limitations:** elevate synthetic label validity, cross-platform drift, finite search, no live E2, and no real telemetry.
15. **Data/code availability:** add exact release commit/tag, HF snapshot hash, manifests, simulator source/binary identity, model artifact policy, and license scope.
16. **AI acknowledgement:** reflect actual ChatGPT/Claude use and human responsibility.

## 19. Prioritized additional experiments

### Must do before submission

| Experiment | Scientific question / hypothesis | Data and procedure | Metrics/statistics | Output |
|---|---|---|---|---|
| L1 validation audit | Is the tree score scenario-general or only row-general? | `data/phase1/l1_v2.jsonl`; run original stratified CV and held-out design-stratum/group CV; do not alter labels | BA, macro-F1, per-class metrics, group bootstrap | `reports/phase1/l1_validation_protocols.csv/json`, validation table |
| L2 complete evidence audit | Can every 240-task headline result be traced to raw rows? | locate complete L2 model outputs/checkpoints; run Phase 1 postprocessor/validator | success, valid, met, harmed, robust, parser failures, Wilson/cluster CI | `reports/phase1/l2_models_final.csv`, failure table |
| Source reconciliation | Are GitHub, HF, and arXiv describing identical frozen data? | download HF snapshot; compare canonical JSONL hashes, row IDs, fields, manifests | exact equality/diff counts | `reports/phase1/public_release_reconciliation.json` |
| Provenance release | Can a reader reproduce a number? | bind commit, dataset, simulator, model, prompt, parser, seed, cache | SHA256 and completeness checks | release manifest and evidence-chain table |

### Strongly recommended

| Experiment | Procedure | Expected contribution |
|---|---|---|
| L1 interference diagnostic | class feature distributions, tree importances, overlap flags, raw response audit | explains zero recall without overclaiming |
| L2 no-harm ablation | reuse stored outputs/simulations where possible; score with and without guard | quantifies safety constraint cost |
| L2 candidate composition | group candidates by one-knob/multi-knob; compute expected random reference per task | clarifies finite search |
| prompt/backend repeats | existing CPU/Metal/repeat/paraphrase assets; add only missing fixed panel | bounds ranking sensitivity |
| expert label audit | use prepared blinded packet; obtain two independent domain raters and adjudication | assesses construct validity; cannot retroactively relabel silently |

### Optional if time permits

[Recommendation] Additional search-pool simulations, a small real/testbed telemetry transfer set, and constrained decoding baselines are useful follow-ups but should not delay the core provenance/L1/L2 audit.

### Not scientifically worthwhile for this submission

[Recommendation] Do not add a full RIC, live E2AP/E2SM-RC stack, many arbitrary model families, a large number of unpowered prompt variants, or a global optimizer claim. These expand scope without fixing the main validity threats.

## 20. Exact scripts, commands, data, and configurations

[Recommendation] Run from the Phase 1 artifact worktree for the 600/240 release, using the repository’s `.venv/bin/python` and read-only copies of outputs. Do not overwrite frozen files.

```bash
# Original implementation checks
cd /Users/awiskarpokhrel/projects/oran-llm-ran-control-main
git status --short
git log --oneline --decorate --all -30
git show --stat 64d1975a

# Historical v1 reports (do not mix with Phase 1)
.venv/bin/python src/level1_eval.py --report
.venv/bin/python src/level2_eval.py --report

# Phase 1 artifact worktree
cd /Users/awiskarpokhrel/projects/oran-llm-gpt-evaluation
sha256sum data/phase1/l0_subset.jsonl data/phase1/l1_v2.jsonl data/phase1/l2_v2.jsonl
.venv/bin/python scripts/phase1_validate.py --help
.venv/bin/python scripts/phase1_analyze.py --help
.venv/bin/python scripts/phase1_analyze_stress.py --help
.venv/bin/python scripts/phase1_figures.py --help
.venv/bin/python scripts/phase1_postprocess.py --help
.venv/bin/python -m unittest discover tests
```

[Recommendation] The next agent should first inspect the actual CLI help and existing manifests before running commands; do not guess flags. Use `scripts/phase1_analyze.py`/`phase1_postprocess.py` as provided rather than creating a parallel evaluator.

[Recommendation] For the L1 tree audit, copy `data/phase1/l1_v2.jsonl` to a temporary analysis path and write only new CSV/JSON output under `reports/phase1/revision_audit/`. For L2, use the existing cached reports and raw rows; do not regenerate tasks or modify `data/phase1/l2_v2.jsonl`.

## 21. Expected outputs and file locations

[Recommendation] The revision agent should produce, outside the frozen dataset and existing figures:

- `reports/phase1/revision_audit/source_of_truth_matrix.csv`;
- `reports/phase1/revision_audit/public_release_reconciliation.json`;
- `reports/phase1/revision_audit/l1_validation_protocols.csv`;
- `reports/phase1/revision_audit/l1_confusion_matrices.csv`;
- `reports/phase1/revision_audit/l1_interference_diagnostic.json`;
- `reports/phase1/revision_audit/l2_failure_decomposition.csv`;
- `reports/phase1/revision_audit/l2_breakdown_environment_intent.csv`;
- `reports/phase1/revision_audit/l2_no_harm.csv`;
- `reports/phase1/revision_audit/l2_candidate_coverage.csv`;
- `reports/phase1/revision_audit/statistical_comparisons.csv`;
- `reports/phase1/revision_audit/revision_figures_manifest.json`.

[Critical repository constraint] Those analyses are recommendations for the manuscript-revision phase. In this audit, only `SCIENTIFIC_REVISION_README.md` may be created or modified. Do not create these outputs now.

## 22. Realistic reviewer objections and responses

1. **Objection:** The 98.83% tree result is leakage. **Response:** Keep it as a protocol-specific reference; add exact nuisance-only baselines and held-out stratum/group validation. If group IDs are unavailable, state that limitation.
2. **Objection:** The labels are simulator artifacts, not faults. **Response:** Agree in scope; call them controlled simulator mechanisms, report screen overlaps, counterfactual checks, and pending expert audit.
3. **Objection:** Zero interference recall means the prompt is broken. **Response:** Show raw-output collapse, parser validity, class prevalence, feature distributions, overlap diagnostics, and a prespecified prompt ablation; do not assert a single cause without evidence.
4. **Objection:** L2 “oracle” implies global optimum. **Response:** Rename it finite-search feasible reference; report candidate composition and explicitly disclaim global optimality.
5. **Objection:** L2 tasks are selected to be solvable. **Response:** Correct; state the conditional estimand: success on feasibility-screened tasks, not arbitrary network-task prevalence.
6. **Objection:** The 5% guard is arbitrary. **Response:** It is a benchmark policy grounded in the implementation; report sensitivity to alternative thresholds as a new analysis or limitation.
7. **Objection:** Frontier results are incomparable. **Response:** Place them in a separate supplementary table with harness, seed, temperature, cap, and one-run status; do not rank them with local models.
8. **Objection:** Quantized local models do not represent full models. **Response:** State Q4_K_M artifact identity and scope; do not claim FP16 equivalence; optionally add a small quantization sensitivity panel.
9. **Objection:** 450 L0 questions are contaminated or narrow. **Response:** identify ORANBench source/pinned revision, disclose source-generated nature, add contamination limitations, and avoid psychometric claims.
10. **Objection:** Related work already evaluates wireless network decisions. **Response:** Narrow novelty to the integrated, paired, simulator-re-executed, no-harm pipeline; add the comparison matrix and 6G-Bench/update search.
11. **Objection:** Platform drift invalidates simulator reproducibility. **Response:** disclose the Linux/macOS drift, pin a single build/platform, publish cache/source/toolchain fingerprints, and prohibit mixed generation/evaluation.
12. **Objection:** Per-UE observations are pseudoreplicates. **Response:** use item/scenario/task units for inference, cluster bootstrap, and never count UEs as independent benchmark tasks.
13. **Objection:** No real RIC or E2 interface is implemented. **Response:** agree; the contribution is a simulator benchmark, not deployment. Define live-interface integration as future work.
14. **Objection:** Model-size correlation is overinterpreted. **Response:** report only descriptive model-level associations and explicitly reject causal conclusions.
15. **Objection:** AI tools contributed to the scientific work. **Response:** acknowledge actual ChatGPT/Claude assistance truthfully while assigning experiment design, verification, and responsibility to the human authors.

## 23. Submission-readiness assessment

[Recommendation] Current status: **not submission-ready for a stronger INFOCOM workshop version until provenance and validation are repaired.** The research idea is suitable, but the paper must close the evidence-chain gap between the public 600/240 claims and the multiple local repository generations.

[Must pass gate] The revision is ready only when: (1) HF, GitHub, Phase 1 data, and arXiv claims are reconciled by hashes; (2) the complete L2 raw result set supporting 240-task tables is identified; (3) the original L1 98.83% is reproduced and labeled correctly; (4) held-out/group limitation or analysis is reported; (5) L2 failure/no-harm/environment/intent breakdowns are in the paper; (6) simulator/platform/model/parser provenance is complete; and (7) all claims are narrowed to simulator-scoped evidence.

## 24. Final implementation checklist for the next ChatGPT agent

- [ ] Work in the existing repository/worktree; do not make a duplicate project.
- [ ] Preserve `SCIENTIFIC_REVISION_README.md` as the only audit deliverable from this task.
- [ ] Treat arXiv v1 as published claim baseline, not automatic ground truth.
- [ ] Keep 76.44%, 48.3%, 98.83%, 40.0%, and 11.9% unchanged unless a transparent correction is issued.
- [ ] Label 200/60 original results as historical v1 and 600/240 Phase 1 results as the corrected release.
- [ ] Verify commit/history wording around `64d1975a`; do not claim it alone contains all final artifacts.
- [ ] Download and hash the Hugging Face snapshot; compare it row-for-row with Phase 1 JSONL.
- [ ] Locate/hash the complete raw L2 240-task model outputs and any imported frontier records.
- [ ] Recompute the L1 tree and nuisance baselines from the 600-row data.
- [ ] Add grouped/held-out-stratum validation if true group metadata exists; otherwise disclose its absence.
- [ ] Produce per-class L1 metrics, confusion matrices, top-label share, and interference diagnostics.
- [ ] Produce L2 invalid/schema/constraint/feasible/met/harmed/success/robust decomposition.
- [ ] Produce L2 environment × intent counts and intervals; do not invent unsupported cells.
- [ ] Show protected-service deltas and no-harm ablation or mark it new work.
- [ ] Explain candidate pool construction and compute the random reference per task.
- [ ] Never call the finite reference global optimality.
- [ ] Use Wilson intervals for simple proportions and task/item/group-aware bootstrap for differences.
- [ ] Use exact McNemar + Holm only for prespecified paired base/fine-tune comparisons.
- [ ] Separate local controlled runs from frontier uncontrolled runs.
- [ ] Add simulator/toolchain/model/prompt/parser/cache fingerprints.
- [ ] Use “KPM-like simulator report,” not “genuine E2SM-KPM.”
- [ ] Avoid production RIC/6G deployment claims.
- [ ] Update related work with verified sources and a narrower novelty claim.
- [ ] Inspect and correct the AI-use acknowledgement according to current IEEE/workshop policy.
- [ ] Resolve code/dataset/model licensing and release scope.
- [ ] Run final manuscript claim-to-artifact verification before submission.

## Final five findings and handoff

1. `[Verified finding]` The public paper’s core 600/240 benchmark and simulator-verified L2 idea are real and supported by substantial Phase 1 assets, but they coexist with older 200/60 repository results.
2. `[Verified finding]` The 98.83% L1 tree score is reproducible under ordinary stratified five-fold CV and is accompanied by strong nuisance-only leakage controls.
3. `[Critical concern]` The tree score does not establish unseen-scenario generalization; group/stratum-held-out validation and an explicit limitation are required.
4. `[Major concern]` L2 is conditional finite-search feasibility and constrained intent satisfaction, not global optimization; failure decomposition and no-harm deltas must be made central.
5. `[Critical concern]` Public GitHub, HF, Phase 1 artifacts, and arXiv must be reconciled by exact hashes before the stronger paper can claim reproducibility.

[Unresolved question] The HF API metadata are verified, including the dataset commit and file inventory, but intermittent DNS/network access prevented downloading the complete HF snapshot for byte-level comparison with the Phase 1 JSONL. The complete 240-task raw and scored local-model roster is now verified in the Phase 1 GPU-import and `results/phase1/l2_v2/` trees. The remaining HF action is a stable snapshot download and exact hash/row-ID comparison before final reproducibility claims.

[Verified finding] Only this requested file was modified by the audit: `SCIENTIFIC_REVISION_README.md`. No manuscript, frozen dataset, existing figure, simulator output, or existing script was modified.

## Revision-sprint execution update (separate branch)

[Verified finding] With author permission, the audit work is isolated on branch `revision-audit-2027`; `main` and the published GitHub branches remain untouched. The branch contains read-only audit scripts and generated audit outputs only; no manuscript source has been edited.

[Verified finding] The branch-wide Phase 1 L2 tables provide a complete 12-model, 240-task scored summary. The authoritative dataset hash is `29e5a4c81eaa0ee39194019ebab96a1a1a4770a4c01490514c7465a9bffae68c`. The exact extracted failure decomposition is in `reports/revision_audit/l2_failure_breakdown.csv`, generated by `scripts/revision_l2_audit.py` from `phase1-benchmark:reports/phase1/l2_models.csv`; provenance is in the adjacent `.provenance.json`.

[Verified finding] The complete L2 local-model summary confirms the published 40.0% Qwen2.5-7B result (96/240), 30.0% Gemma2-2B-Tele (72/240), 25.83% Gemma2-2B (62/240), 23.75% Gemma2-2B-ORANSight (57/240), 20.42% Qwen2.5-7B-ORANSight (49/240), and 0/240 for both Llama3.2-1B variants. It also confirms the paper’s finite random reference of 11.9116% and the 22-task count where the metric-best candidate differs from the guard-feasible reference.

[Verified finding] The L2 failure decomposition shows that invalidity is substantial and model-dependent: 29/240 Gemma2-2B-ORANSight, 36/240 Gemma2-2B, 98/240 Llama3-8B, 169/240 Llama3.1-8B-ORANSight, 68/240 Llama3.1-8B, 75/240 Phi3.5-mini, 24/240 Qwen2.5-7B-ORANSight, 27/240 Qwen2.5-7B, and 89/240 Tele-Llama3-8B. The two Llama3.2-1B variants are invalid on all 240 tasks; their truncation counts are 75 and 119 respectively. This must appear as a failure-stage table, not only as narrative.

[Verified finding] The accepted L2 strata are not a full Cartesian product: congestion has 30 URLLC-delay and 30 eMBB-delivery tasks; coverage has 30 SINR-coverage and 30 eMBB-delivery; interference has 43 SINR-coverage and 17 URLLC-delay; slice imbalance has 34 URLLC-delay and 26 eMBB-delivery. The four other environment/intent combinations are prespecified structural zeros. The paper should include these exact counts and not describe the task set as balanced across all intent families.

[Verified finding] The Phase 1 release receipt records dataset validation and cache-evidence recomputation, while the later `l2_models.csv`/`l2_summary.md` records complete model scoring. The earlier `l2_publication.json` has `inference_complete: false` because it is an intermediate GPU-v2 dataset handoff; it must not be used as evidence that final model scoring was incomplete.

[Proposed analysis] The L1 grouped audit script is `scripts/revision_l1_group_audit.py`; it reads the frozen dataset through `git show phase1-benchmark:data/phase1/l1_v2.jsonl` and writes `reports/revision_audit/l1_group_audit.json`. It tests ordinary stratification, held-out design cells, and held-out design-cell-plus-replicate groups. The data contain 24 shared nuisance design groups and 120 design-plus-replicate groups, with five replicates in each root-cause × nuisance cell.

[Verified finding] The exact sklearn audit has now been run with the project environment (`scikit-learn 1.9.1`, `pandas 3.0.6`) using the same preprocessing and estimator as `src/level1_eval.py::tree_baseline`. It reproduces the official ordinary stratified five-fold result exactly: balanced accuracy = 0.9883, accuracy = 0.9883, macro-F1 = 0.9883. The same implementation gives design-group held-out BA = 0.9917 and design-plus-replicate-group held-out BA = 0.9967. These groups are design-condition groups available in the dataset, not independent unseen simulator seeds; report them as a validation-protocol sensitivity result, not as proof of external generalization. The exact output is `reports/revision_audit/l1_sklearn_group_audit.json`.

[Recommendation] The current paper text is scientifically stronger than the arXiv abstract because it already says that 98.83% is within-distribution, that group-held-out generalization is not established, that earlier versions are excluded, and that the benchmark does not establish production RAN readiness. Preserve this language. The next manuscript edit should add the exact L2 failure/stratum tables and replace “balanced” task wording with “60 per environment, feasibility-driven supported intent strata.”

[Verified finding] The raw Phase 1 inference artifacts are now traced for all 12 local models by `scripts/revision_l2_raw_verification.py`. The resulting `reports/revision_audit/l2_raw_verification.csv` shows 240 rows, 240 unique task IDs, and exact agreement with the scored summary's `n`, `complete`, and invalid counts for every model. All 12 files are JSONL artifacts from the `gpu-v4` imports. The raw file SHA-256 values are recorded in that CSV.

[Verified finding] The inference JSONL files contain parser fields (`parse`, `valid`, `problems`, `raw`, model identity and timing), while the scored `results/phase1/l2_v2/*.jsonl` files additionally contain `value`, `met`, `success`, `robust`, `gain`, `harm`, and simulator summaries. The enhanced audit now compares both layers: all 12 base models have 240 scored rows, and success/met/robust/met-but-harmed counts exactly match `reports/phase1/l2_models.csv`. This is the complete evidence chain for the base local-model L2 table, not merely a parser-level check. The raw file SHA-256 values for both layers are recorded in `reports/revision_audit/l2_raw_verification.csv`.

[Recommendation] In the revised paper, cite this evidence chain explicitly: raw model JSONL → parser/validation counts → simulator-scored Phase 1 CSV → published L2 table. Keep the `l2_models.csv` source commit/ref and the raw artifact hashes in an availability appendix or repository manifest. This resolves the earlier concern that the complete 240-task roster was absent from the ordinary `results/level2/` directory; it is present in the Phase 1 GPU-import tree.

[Verified finding] A later Phase 1 report, `reports/phase1/l2_gpu_returns_20261017_phi4/l2_models.csv`, records Phi-4-14B at 24/240 = 10.0%, with 122/240 invalid and 0/240 cutoff. This is not a row in the base 12-model `reports/phase1/l2_models.csv`; it must be labeled as a later separately imported run if retained. Do not silently merge it into the original local-model comparison or use it to alter the published 40.0% best-local headline.
