# Phase 1 benchmark plan: making the O-RAN LLM benchmark ready for peer review

*2026-10-06. Sources: a deep-research run (21 sources fetched; each of 25 claims checked by 3 independent verifiers; 22 confirmed, 3 refuted), plus an audit of this repo at commit `2001bcb`. Parts marked **[repo]** come from our own code and results. Parts marked **[unverified]** are recommendations that no checked source supports.*

---

## 0. Bottom line

1. **The statistics are mostly right already.** `src/oranllm/stats.py` uses three methods: Wilson intervals for single-model accuracy, an exact McNemar test for fine-tune vs. base pairs, and Holm correction. This is what the small-sample literature recommends. Three things are missing: an interval on the *difference* between models, a power or minimum-detectable-effect (MDE) analysis, and a measured reproducibility check.
2. **The biggest risk for review is not the statistics. It is that the benchmark does not yet separate models.** [repo] On L1, 10 of the 12 models give one label for 77–100% of scenarios (the `top_label` column), and every model lands between 0.12 and 0.275 accuracy, against 0.20 chance. A decision tree reaches **0.97** on the same reports. So the task is solvable, but every LLM tested is below the point where it can be measured. Reviewers will ask whether the benchmark is broken, or the prompt is, or the models are. We have to show that *some* model (a frontier one) reaches the top of the scale.
3. **Every fine-tune/base gap we have is smaller than the MDE.** [repo] With the observed discordant counts, the smallest gap we can detect after Holm correction across 6 pairs is about **14–16 points on L1** and **15–23 points on L2** (§1.3). The current pair results (all Holm p ≥ 0.21) must therefore be reported as "no gap larger than X". They cannot be reported as "fine-tuning doesn't help".
4. **Efficiency numbers can't be compared yet.** [repo] `latency_s` is recorded, but the runs mixed laptop partial offload with the GPU-host router.
5. **Realism has to be stated honestly.** The telemetry is E2SM-KPM-*like*: per-UE JSON from 5G-LENA, with no E2AP encoding, no RC control path and no O1 PM/FM data. Write it up as a stated scope, and add a small external-validity check.

---

## 1. Statistical validation of the test harness

### 1.1 What is already right (keep it)

| Item | Where | Assessment |
|---|---|---|
| Wilson 95% CI on accuracy | `stats.wilson`, all summaries | Correct. CLT/Wald intervals undercover at these N; nominal 95% gives about 92.5% at N=100 (Bowyer et al., ICML 2025, arXiv 2503.01747). |
| Paired design: every model answers the same items | L1/L2 evaluators | Correct. A paired design removes variance at no extra cost (Miller 2024, arXiv 2411.00640). |
| Exact McNemar test for fine-tune vs. base | `stats.mcnemar_p` | Correct. Dietterich (1998) found McNemar is the only test with acceptable Type I error when each model runs once. Ours is the exact version, which is stricter than his χ² version. |
| Holm correction across pairs | `stats.holm` | Correct, and appropriate for a small family (6 pairs). |
| As-run vs. parser-v2 table | `asrun_*` columns | A good practice. It measures extraction noise; keep it in the paper. |
| Non-LLM reference rows (decision tree, majority, cell-count, no-op, random candidate, oracle) | summaries | Very valuable. They set the bottom and top of the scale (see §3.3). |

### 1.2 What to add

1. **A CI on the paired difference** next to every McNemar p-value. Use a Newcombe/Tango score interval for paired proportions, or a paired-Bayes interval, which keeps nominal coverage at every N (Bowyer et al.). Report the discordant counts *b, c*, which we already have. Don't use an unpaired difference-of-proportions test.
2. **An MDE table** for each level and pair (§1.3). It belongs in the paper and should also set the size of the v2 dataset.
3. **Stratification instead of clustering.** [repo] All 60 L2 environments are distinct, and so are the 200 L1 seeds, so there is no strong clustering to correct for. The refuted claim of "clustered SEs over 3× larger" doesn't apply here. Items are stratified, though: 4 environment types × 3 intent families on L2, and 5 classes × {2, 3} cells on L1. Report per-stratum accuracy with Wilson CIs, and as a robustness check run a **stratified bootstrap** (resample within strata, 10k replicates) of the headline differences.
4. **Chance-corrected metrics for L1.** Accuracy hides label collapse, so the main L1 metric should be **macro-F1** or **balanced accuracy** plus **Cohen's κ**, with accuracy secondary. Also report a *label-bias index*, the `top_label` share, which we already compute. [unverified: standard practice]
5. **L2: keep the binary "success" as the primary metric** (McNemar works on it). Use `gain`, which is continuous, as secondary, with a paired **Wilcoxon signed-rank** test or a paired bootstrap CI.

### 1.3 Power: what we can detect now [repo, computed from `results/level*/summary.md`]

The approximate MDE at α = 0.05 and 80% power is δ ≈ (z_α + z_β)·√(p_disc / n), using the z-approximation in Miller 2024, Eq. 9/10. Use it for planning only; the test itself stays exact McNemar.

| Level | n | Observed discordance | MDE (unadjusted) | MDE (Holm, 6 pairs) |
|---|---|---|---|---|
| L1 | 200 | 0.32–0.45 | 11–13 pts | **14–16 pts** |
| L2 | 60 | 0.12–0.25 | 12–18 pts | **15–23 pts** |

**To reach an MDE of about 8 points on L2** you need roughly 4× the tasks (≈240). Generating 60 tasks takes about 18 h, so 240 would take about 3 days of simulation (it can be resumed). For L1, about 600 scenarios brings the MDE near 8 points. The other option is to pre-register the primary comparisons, for example only "best fine-tune vs. its base" per level, which shrinks the Holm family.

### 1.4 Reproducibility

Greedy decoding with a fixed seed does **not** guarantee identical outputs. On vLLM, 1,000 temperature-0 runs gave 80 different completions, because the kernels give different results at different batch sizes (Thinking Machines, 2025). For our setup (llama.cpp, one request at a time), outputs are likely stable on a fixed build, hardware and `LLM_NGL`. They can still change across backend, offload split, llama.cpp version and router parallel slots. Actions:

- **A provenance record per results file:** llama.cpp commit, CUDA or CPU backend, GPU model, `LLM_NGL`, `LLM_THREADS`, context size, the GGUF file's SHA256 and quant type, local or router serving, prompt template hash, parser version. This could be a `results/level*/<model>.meta.json` written by `llm.py`. [repo: not recorded today]
- **A flip-rate experiment:** re-run 2–3 models on the full L1 set and an L2 subset under (a) the same host twice, (b) laptop vs. GPU host, (c) two `LLM_NGL` values. Report the % of items whose parsed answer changes, and show it is well below the effect sizes we claim.
- **Prompt sensitivity:** run 2–3 paraphrases of the L1/L2 prompt on a subsample (e.g. 60 items) for 3 models. This addresses the "you just found a bad prompt" objection, which matters most for L1 given the label collapse.
- **Simulation side:** the `data/sim_cache` keys already hash the parameters and the simulator source. That is a strong point; say so. Report the Mac/Linux difference on dynamic KPIs (`reports/level2planning/cross_machine_repro.md`).
- **Quantization:** a Q4_K_M result is a result for *that artifact*. The claim that low-bit GGUF is a faithful stand-in for FP16 was **refuted 0–3**. State this; optionally run one Q8_0 or FP16 control per family on a GPU host.

### 1.5 Normalizing efficiency across hardware

The verified points: efficiency can only be compared *within a fixed, reported serving setup*. Batch size, context length and quant format each change energy per token by about 25–30% (TokenPowerBench, arXiv 2512.03024). The best quant format also changes between one-request-at-a-time and batched serving (Kurtic et al., ACL 2025, arXiv 2411.02355). Those numbers come from datacenter vLLM runs, so only the *direction* applies to llama.cpp.

The protocol:

| Tier (named, fixed) | Example | Regime |
|---|---|---|
| Edge-constrained | GTX 1650 4 GB, partial offload, or CPU-only | single stream |
| Edge-GPU | one 24 GB consumer GPU, full offload | single stream |
| Cloud | A100/H100 or API endpoint | single stream (and optionally batched) |

For each model × tier, report:
- **TTFT** (time to first token) and **decode tokens/s**, each at a fixed prompt length. llama-server returns `timings.prompt_ms`, `prompt_per_second`, `predicted_per_second`; record these instead of only wall-clock `latency_s`. [repo]
- **Seconds per task, end to end** (what an operator experiences), and **output tokens per task**. This exposes verbose models.
- **Peak VRAM/RAM.**
- **Energy:** NVML for the GPU plus RAPL for the CPU, sampled on one shared timestamp, or an external meter on edge boards. **Subtract an idle baseline** (median, re-measured per session) and say whether figures are marginal or whole-system (Husom et al., arXiv 2504.03360). Consumer GeForce cards may give poor NVML power readings. **Do not** split energy into prefill and decode (refuted 0–3).
- **API models:** report wall-clock latency and cost per task only, labeled "not hardware-comparable".

Never quote one efficiency number per model without its tier.

---

## 2. Dataset and scenario sufficiency

### 2.1 How representative the data is today [repo + verified]

| Telemetry type | In the benchmark? | Notes |
|---|---|---|
| E2SM-KPM per-UE measurements | **Partly** | The values are right (RSRP, RSRQ, SINR, MCS, BLER, throughput, delay, loss, jitter), but the format isn't: a static JSON snapshot, not E2AP/ASN.1 indication messages, and no time series. |
| End-to-end flow KPIs | Yes | Keep them. PHY/MAC KPMs alone do not represent the user experience (Bonati et al. 2024, arXiv 2409.16217). Label them "end-to-end flow statistics", not QoE. |
| E2SM-RC control | **Implicitly**, as L2 knobs | The knobs (TX power, bandwidth, numerology, scheduler, power offsets) are closer to O1/configuration changes than to RC per-UE actions. Describe them as such, or map each one to an RC style. |
| O1 PM/FM logs, alarms | **No** | State this as a scope limitation, or add it as a future level. |
| Spec knowledge | L0 (ORANBench, 1,500 MCQs) | **The questions were generated and validated entirely by Gemini-1.5, with no human review** (ORAN-Bench-13K, arXiv 2407.06245). Contamination risk for ORANSight, which was built from the same specs. [repo] `results/level0/` is **empty**: L0 hasn't been run or committed. |

Data-validity problems a reviewer will catch [repo]:
- **The UE-count leak:** UE count alone scores about 0.38 on L1. `scenarios.py` lines 58–88 sample 8–14 UEs for congestion/slice_imbalance and 2–6 for the other classes. **Fix this before publication** (the fix is already in CLAUDE.md), and add the UE-count baseline row next to the cell-count row.
- **The L1 decision tree scores 0.97**, so L1 is easy for a feature-based classifier. That's good (labels are identifiable). Present it as "solvable from KPIs; LLMs fail to read them", not as a ceiling LLMs should reach.

### 2.2 Structured generation strategy (v2 dataset)

Use a **factorial, stratified design** so every cell of the design has enough items for a per-stratum CI:

1. **Strata (L1):** 5 root-cause classes (normal, congestion, coverage, interference, slice_imbalance) × cell count {2, 3} × load bins (UE count from one *shared* range, binned in 3) × traffic mix (URLLC/eMBB ratio, packet rate). Balance every class across all nuisance bins. This is the rule that already fixed the cell-count leak; apply it to every new feature.
2. **Normal baselines with variation:** "normal" should cover the whole range of healthy load (low, mid, near capacity), so the model can't learn "high load means fault".
3. **Rare faults as a separate stress split:** combined causes (e.g. coverage + congestion), borderline severities near the `symptoms_match` threshold, and a low-prevalence split (e.g. 90% normal, 10% fault) scored with precision/recall. Keep the main split balanced for accuracy, and use the imbalanced split to measure operational false-alarm rate.
4. **Severity ladder:** for each fault class, sample severity on a known axis (interferer power, UE distance, offered load / capacity) and report accuracy vs. severity. This gives a difficulty curve rather than one number.
5. **Traffic variation:** traffic should be precise and documented. Use the ns-3 application parameters (packet size, interval, on/off) as the controlled variables, and record the realized offered load from FlowMonitor. Time-varying traffic (diurnal shapes) needs a multi-snapshot report. That would be a v3 "temporal" sub-level, not v2.
6. **Spec-faithful naming (cheap, high value):** rename report fields to 3GPP TS 28.552 / E2SM-KPM measurement names (`DRB.UEThpDl`, `DRB.RlcSduDelayDl`, `RRU.PrbUsedDl`, `L1M.RS-SINR`, …), so the input looks like what an xApp receives.
7. **External-validity check:** a small held-out L1 set (e.g. 50 items) from a second source, either the **Colosseum twinned-trace dataset** (Bonati et al.: more than 500 h of PHY/MAC/app KPMs) or **ns-O-RAN** (arXiv 2305.06906; ns-3 mmWave with real E2SM-KPM/RC to a near-RT RIC). Moving the main simulator to ns-O-RAN would be costly (it uses LTE-NSA mmWave, not 5G-LENA). Use it only for the transfer test.
8. **L0 audit:** two annotators label a stratified sample of 100–150 ORANBench items as correct, wrong, or ambiguous. Report the item-error rate, and report L0 both with and without the flagged items.
9. **Release a datasheet** (NeurIPS D&B-style): generator seeds, the `sim_cache`, the class definitions, the leak checks, and the license.

---

## 3. Model evaluation protocol

### 3.1 Roster [unverified: no checked source covered model choice; pin exact versions and access dates at run time]

The current 12 models are a strong *core* for the fine-tune-vs-base question. To make a field-standard baseline they need a top end (to show the benchmark can be solved) and a size ladder.

| Group | Keep / add | Why |
|---|---|---|
| **Domain pairs (core)** | Keep all 6 pairs: ORANSight-2.0 ×4, Tele-LLMs ×2, and their bases | The paper's central comparison. |
| **Telecom fine-tunes, larger** | Add any of TelecomGPT, Tele-LLMs 8B, or larger ORANSight variants whose weights are public | Reviewers will ask "did you try the biggest domain model?" |
| **Open general models, size ladder** | Qwen3 (4B → 8B/14B → 32B), Llama 3.1/3.3 (8B → 70B), Gemma 3 (4B → 12B → 27B), Mistral Small (24B), Phi-4 (14B) | Gives a size-scaling curve within each family. |
| **Open reasoning models** | One reasoning-mode model (e.g. Qwen3 with thinking enabled, a DeepSeek-R1 distill, or gpt-oss) | Tests whether reasoning fixes L1 label collapse. Report its token cost. |
| **Open frontier** | One large open MoE (DeepSeek-V3-class or Qwen3-235B-class) via a cloud host | Upper bound for open weights. |
| **Proprietary frontier** | One each from Anthropic (Claude), OpenAI (GPT) and Google (Gemini): a flagship and a small/fast tier | Shows the top of the scale. Small vs. flagship gives the vendor's own speed/accuracy trade-off. |

Rules for every model: the same prompt, the same token budget and the same parser, as in the uniform-eval rule already in this repo. Use greedy or temperature 0 where the API allows. For APIs that ignore the seed, run 3 repeats and report the mean and range. Record the model ID string and the access date. Thinking or reasoning modes are a *separate configuration* with their own row, never mixed into the default.

### 3.2 Scoring matrix

Normalize each level onto **0 = trivial baseline, 1 = oracle**, so the levels can be compared:

```
headroom_score = (model − floor) / (ceiling − floor)
  L0: floor = 0.25 (4-way chance)        ceiling = 1 (or human-audited max)
  L1: floor = 0.20 (majority/chance)     ceiling = decision tree 0.97        metric: macro-F1 / balanced acc
  L2: floor = random-candidate 0.091     ceiling = oracle-best 0.95          metric: success; gain secondary
```

Then report the following:

| Axis | Metric | Plot |
|---|---|---|
| Domain accuracy | Headroom score per level, with Wilson CI (or a bootstrap CI for the normalized score) | Grouped bars per model, with reference lines at 0 and 1 |
| Robustness | L2 `robust` and `harmed` rates; L1 per-severity accuracy | Stacked bars; accuracy-vs-severity curve |
| Reliability of the output format | invalid, cut_off, copies_example, label-bias (`top_label`) | Heatmap of models × failure modes |
| Efficiency (per tier) | s/task, tokens/task, peak memory, J/task | **Pareto scatter: headroom score vs. s/task (log)**, one panel per tier, frontier highlighted |
| Domain effect | Δ(fine-tune − base) with paired CI and Holm p | Forest plot with an MDE band shaded |

The **failure-mode heatmap** and the **Pareto plot** answer "where do LLMs fail or succeed". The **forest plot with the MDE band** answers the domain-fine-tuning question honestly.

---

## 4. Paper outline

**Working title:** *ORAN-LLM-Bench: A Standardized, Simulation-Grounded Benchmark for Evaluating LLMs in O-RAN Systems*

**Venue choice.** IEEE TNSM suits the full scope (three levels, efficiency, a dataset release, about 14 pages). INFOCOM's page limit forces dropping either the efficiency part or L0. [unverified: check the current calls for papers]

1. **Introduction.** The promise of LLM-driven rApps and xApps; the gap: existing telecom benchmarks (TeleQnA, ORAN-Bench-13K, TSpec-LLM, TeleMath) test *knowledge* only. Contributions: (i) a 3-level benchmark from knowledge to interpretation to closed-loop decision; (ii) a simulation-in-the-loop scorer for L2; (iii) a paired statistical protocol; (iv) an evaluation of N models across tiers; (v) open release.
2. **Background and related work.** O-RAN architecture (E2, E2SM-KPM/RC, O1, near-RT/non-RT RIC); telecom LLM benchmarks; domain LLMs (ORANSight-2.0, Tele-LLMs, TelecomGPT); simulation and twin datasets (ns-O-RAN, OpenRAN Gym/Colosseum); statistical practice in LLM evaluation (Miller 2024; Bowyer et al. 2025).
3. **Benchmark design (Method).**
   - 3.1 Level taxonomy and the capability each level isolates (figure: pipeline diagram).
   - 3.2 L0: the ORANBench subset, the audit, contamination.
   - 3.3 L1: the simulator (`sim/oran-kpm-scenario.cc`, including the two `cttc-nr-demo` fixes and strongest-cell attachment); class definitions (`scenarios.py`); the `symptoms_match` filter; the report format (`kpm.to_text`) and what is hidden from the model; the **leakage controls** (cell-count, UE-count, decision tree).
   - 3.4 L2: the knob space (`sim.KNOBS`), intents (`intents.py`), the oracle search, the noise margin, the success/harm/robust definitions, the re-simulation loop, and the `sim_cache`.
   - 3.5 Answer extraction: parser v2 rules, and the as-run vs. v2 policy.
4. **Evaluation framework.**
   - 4.1 Models and serving: the roster table (quant, size, family, base); llama.cpp setup; the uniform prompt, budget and decoding rule.
   - 4.2 Metrics and normalization (§3.2).
   - 4.3 Statistical protocol: Wilson, exact McNemar with a paired CI, Holm, MDE, stratified bootstrap.
   - 4.4 Reproducibility: provenance record, flip rate, prompt sensitivity, cross-machine simulation repro.
   - 4.5 Efficiency measurement: tiers, metrics, energy convention.
5. **Results.**
   - Table: headline per level (normalized score with CI).
   - Fig: model × level headroom bars, with baselines.
   - Fig: L1 confusion matrices for the best, median and a label-collapsed model (from `results/level1/confusion_*.csv`).
   - Fig: L2 success by environment type × intent family (from the summary table).
   - Fig: forest plot of fine-tune − base, with the MDE band.
   - Fig: Pareto front, accuracy vs. s/task, one panel per tier.
   - Fig: failure-mode heatmap (invalid, cut_off, label bias, harm).
   - Table: as-run vs. parser-v2 (shows how sensitive scores are to answer extraction).
6. **Analysis and discussion.** Why models collapse to one label (prompt? class definitions? reading the numbers?); the effect of scale and reasoning; whether domain fine-tuning helps on *knowledge* (L0) but not on *interpretation or decision* (L1/L2); edge feasibility.
7. **Threats to validity.** Simulator realism (E2SM-KPM-like, no RC/O1 messages, no mobility or handover); quantized artifacts; the LLM-generated L0; contamination; the Mac/Linux simulation difference; statistical power.
8. **Conclusion and Phase 2 pointer.** One paragraph only.
9. **Artifact appendix.** Repo, `data/sim_cache`, datasheet, exact commands from CLAUDE.md, model hashes.

---

## 5. Prioritized to-do list for Phase 1

| # | Task | Effort | Unblocks |
|---|---|---|---|
| 1 | Fix the UE-count leak; regenerate L1 (about 600 items, factorial design); add the UE-count baseline row | ~1 day + sim | dataset validity, MDE |
| 2 | Run a frontier/proprietary model on L1 and L2 to show they can be solved | hours | the "is the benchmark broken?" objection |
| 3 | Run L0 for all models and audit 100–150 items | 1–2 days | L0 results (empty now) |
| 4 | Add the paired-difference CI, MDE table, stratified bootstrap, macro-F1/κ to reports | ~half a day | stats section |
| 5 | Write a provenance `.meta.json`; capture llama-server `timings`; run the flip-rate experiment | ~1 day | reproducibility |
| 6 | Expand L2 to about 240 tasks | ~3 days sim (resumable) | L2 power |
| 7 | Efficiency runs per named tier, with idle-subtracted energy | 1–2 days | Pareto figure |
| 8 | Rename KPM fields to TS 28.552 names; build a 50-item external transfer set | 1–3 days | realism |

---

## Sources (verified by the deep-research run)

- Miller, *Adding Error Bars to Evals*, arXiv 2411.00640
- Bowyer, Aitchison, Ivanova, *Position: Don't use the CLT in LLM evals with fewer than a few hundred datapoints*, ICML 2025, arXiv 2503.01747
- Dietterich, *Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms*, Neural Computation 1998
- Wang, LLM eval variance decomposition, arXiv 2512.21326 (preprint)
- Thinking Machines, *Defeating Nondeterminism in LLM Inference*, 2025 (blog)
- TokenPowerBench, arXiv 2512.03024 (preprint)
- Kurtic et al., *"Give Me BF16 or Give Me Death"? Accuracy–Performance Trade-offs in LLM Quantization*, ACL 2025, arXiv 2411.02355
- Husom et al., edge LLM energy measurement, arXiv 2504.03360 (preprint)
- Gajjar & Shah, *ORAN-Bench-13K*, arXiv 2407.06245
- Lacava et al., *ns-O-RAN*, arXiv 2305.06906
- Bonati et al., *OpenRAN Gym*, arXiv 2207.12362
- Bonati et al., Colosseum twinned-trace dataset, arXiv 2409.16217
- ORANSight-2.0, arXiv 2503.05200

**Refuted during verification (do not cite):** "clustered SEs over 3× naive" (1–2); "J/token separable into prefill and decode across hardware" (0–3); "low-bit GGUF is a faithful stand-in for full precision" (0–3).
