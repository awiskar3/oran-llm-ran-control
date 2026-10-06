# Phase 1 requirement checkpoint

In-progress audit, not a final handoff. Execution-dependent requirements remain incomplete until their experiments finish.

| Plan section | Requirement | Status | Evidence / remaining work |
|---|---|---|---|
| 0;1.1 | Preserve paired evaluation, Wilson intervals, exact McNemar and six-pair Holm | COMPLETE | Executed on all 19 L0 configurations. New L1/L2 tables remain dependent on unfinished model runs. |
| 1.1;4.5 | Retain as-run versus parser-v2 evidence | COMPLETE | Read-only extraction of frozen v1 records; source SHA256 recorded. No historical rewrite. |
| 1.1;3.2 | Non-LLM references: majority/chance, counts, KPI tree, no-op, random candidate, finite oracle | PARTIAL | L0 and full L1 references executed; final L2 references await 240 tasks. |
| 1.2.1 | Paired-difference interval and discordant counts | COMPLETE | Explicitly labeled Jeffreys paired Bayesian credible interval; deterministic paired bootstrap also supplied. |
| 1.2.2;1.3 | MDE table and powered expansion | PARTIAL | 600 L1 items complete; 240 L2 target remains in generation. Zero-discordance plug-in MDE is null with sensitivity, not evidence of equivalence. |
| 1.2.3 | Per-stratum Wilson uncertainty and deterministic 10k stratified bootstrap | PARTIAL | Implemented/tested and executed for L0; final L1/L2 comparisons pending. No invented clustering. |
| 1.2.4 | Balanced accuracy, macro-F1, kappa and label-bias share for L1 | PARTIAL | Reference results complete; all model results pending. |
| 1.2.5 | L2 primary binary success and paired continuous gain inference | PARTIAL | Implemented/tested, including harmful metric-best versus feasible reference and infinite-baseline semantics. Full experiment pending. |
| 1.4 | Content-bound result provenance and safe resume | COMPLETE | Dataset/prompt/model/artifact/parser/template/server/simulation identities; locks and incompatible-resume regression tests. |
| 1.4 | Full-L1/fixed-L2 three-model same-host repeats | PARTIAL | Implemented; waiting for prerequisite primary results. |
| 1.4 | CPU/Metal offload and two-paraphrase flip-rate controls | PARTIAL | Fixed stratified 60-item subset prepared; runs pending primary results. |
| 1.4 | Fresh laptop/GPU-host inference comparison | BLOCKED | No second host or remote GPU endpoint available. Local CPU/Metal controls do not substitute for cross-host comparison. |
| 1.4 | Simulator provenance and historical Mac/Linux discrepancy | COMPLETE | 4909 archived source files verified; exact dirty NR helper patch preserved; historical cross-machine results clearly labeled historical. |
| 1.4 | Q4 artifact qualification and optional higher-precision control | PARTIAL | Q4 claims qualified. Optional Q8/FP16 family controls not executed; suitable larger GPU host unavailable. |
| 1.5 | Named fixed serving tiers and fixed-token TTFT/decode/RSS | PARTIAL | Infrastructure and streamed-token fixture tests ready; isolated CPU/Metal measurements wait for concurrent workers to finish. |
| 1.5 | End-to-end task latency and output tokens per level/tier | PARTIAL | 20 tasks/level/configuration/tier configured, including uncached L2 simulations; inference-only latency separately labeled. Execution pending. |
| 1.5 | Idle-subtracted reliable energy and independent VRAM | BLOCKED | powermetrics requires unavailable sudo password; no NVML/RAPL/external calibrated meter. Unified server RSS measurable; independent VRAM/energy remain null. |
| 1.5 | API latency and cost, separate from local hardware | BLOCKED | Adapters ready; no authorized authenticated provider endpoint/credentials or actual billed requests. No fabricated latency/cost. |
| 2.1;2.2.6 | Honest KPM/flow/configuration naming and RC/O1/temporal scope | COMPLETE | Spec-style names carry proxy suffixes; flow delay is not claimed as RLC delay; no live E2AP/RC/O1/time-series claim. |
| 2.1;2.2.1 | UE-count, cell/slice coupling and nuisance leakage controls | COMPLETE | All 600 items validated; exact marginal/joint balance; observed counts; traffic-only classifiers; fixed-carrier routing correction. |
| 2.2.1 | 600-item balanced factorial main L1 dataset | COMPLETE | 120/class, 2 cells counts, 3 shared UE bins, 2 mixes, 2 severities, 5 replicates; cross-validated KPI tree BA .9883. |
| 2.2.2;2.2.5 | Healthy capacity variation and controlled/realized traffic | COMPLETE | Healthy low/mid/near-capacity controls; equal configured per-class traffic; FlowMonitor realized offered Mbps retained. Temporal traffic remains a future v3 scope. |
| 2.2.3 | Low-prevalence split with precision/recall/false alarms | PARTIAL | 300-item 270-normal/30-fault design; generation and model evaluations pending. |
| 2.2.3 | Near-boundary severity stress split | PARTIAL | Failed initial pilot preserved. Fixed-seed threshold search pilots in progress; full 96-item experiment not yet executed. |
| 2.2.3 | Combined causes and multi-cause scoring | PARTIAL | Two-item counterfactual smoke passed; full 60-case experiment and uniform multi-cause evaluation pending. |
| 2.2.4 | Known-axis severity ladder and model difficulty curves | PARTIAL | Two-severity main dataset complete; model curves pending. No assertion that every random realization worsens monotonically. |
| 2.2.7 | 50-item independent external transfer benchmark | BLOCKED | Strict adapter/schema validated. Compatible independently evidenced root-cause labels/trace access absent; Colosseum catalog access failed, ns-O-RAN/RIC runtime unavailable. No forced taxonomy or simulated human gold. |
| 2.2.8 | L0 120-item independent two-rater audit and flagged-item sensitivity | REQUIRES HUMAN REVIEW | Blank stratified material, instructions, annotation/adjudication schema and analysis prepared. Genuine human annotation cannot be completed autonomously. |
| 2.2.9 | Datasheet, seeds, definitions, leakage checks, licenses and cache | PARTIAL | Datasheet/provenance prepared; final L2/stress composition pending. Release license and underlying source redistribution require author review; model weights not committed. |
| 3.1 | Six core pairs evaluated uniformly across L0/L1/L2 | PARTIAL | All 12 core L0 runs complete; L1 active; L2 waits for complete data. |
| 3.1 | Larger public telecom, general size controls and separate reasoning configuration | PARTIAL | Seven added configurations available and L0 complete, including Tele-8B, Qwen3-8B, Gemma3-4B/12B, Phi4-14B and thinking Qwen3-4B. L1/L2 pending; full large cloud ladder unavailable on this host. |
| 3.1 | Large open frontier and six proprietary flagship/fast rows | BLOCKED | Provider adapters and exact-ID/repeat validation implemented; no credentials/pinned accessible models/remote frontier host. No requests or fabricated results. |
| 3.1 | Uniform prompts/parsers/budgets/decoding and pinned native interfaces | COMPLETE | Same task text/rules; documented native Tele templates validated independently. Historical fallback preserved. Three-repeat API policy ready but inaccessible. |
| 3.2 | Empirical headroom references and uncertainty | PARTIAL | L0 complete; L1 new CV reference rather than frozen .97; L2 expected random/finite-feasible reference rather than frozen v1 constants. Final L1/L2 pending. |
| 3.2;4.5 | Headroom, failure, domain/MDE, severity, confusion, L2-stratum and Pareto figures | PARTIAL | L0 figures generated; forest visually reviewed. L1/L2/stress/efficiency panels pending final actual data; no invented measurements. |
| 4.1-4.4 | Introduction, related work, pipeline figure, design and evaluation methods | PARTIAL | Draft and methods provided. Authors must review source claims and final contribution wording. |
| 4.5-4.6 | Final tables, failure analysis, scale/reasoning/domain effects and edge feasibility | PARTIAL | Executed L0 and L1-reference findings recorded, including negative results. Final all-level conclusions await experiments. |
| 4.7-4.9 | Threats, Phase 2 pointer and reproducible artifact appendix | PARTIAL | Scope/quantization/contamination/cross-host/power limitations explicit. Final artifact manifests and complete handoff await finished local runs. |
| 2.1;2.2;4.7 | Audit necessary symptom-screen overlap and avoid claiming disjoint causal gold | PARTIAL | 29/600 overlaps recorded without changing primary labels; uniform post-hoc 571-case class-weighted sensitivity implemented/tested. Final model sensitivity and independent expert adjudication pending. |
| 5.1-5.8 | Complete prioritized to-do list and final requirement review | PARTIAL | Every substantive section mapped here; local experiments ongoing. This inventory is a checkpoint, not a final handoff. |
