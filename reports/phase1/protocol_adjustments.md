# Scientific adjustments to the Phase 1 plan

These decisions preserve the research question and apply uniformly to models.
They do not change the authoritative plan or frozen historical artifacts.
Experiment execution remains incomplete; the requirement inventory records
what is implemented, executed, pending or externally unavailable.

1. **MDE is not an effect bound.** The introductory suggestion to report
   non-significant pairs as “no gap larger than X” cannot follow from an MDE.
   We report the observed paired difference, uncertainty, discordant counts,
   Holm-adjusted test and planning MDE. Non-significance establishes neither
   equivalence nor an upper bound on improvement. Intervals are pointwise;
   they do not have simultaneous six-comparison coverage. The primary
   frequentist significance decision uses the six-pair Holm correction.

2. **Reference scores are measured on the new dataset.** The plan's historical
   .97 L1 tree and .091/.95 L2 floor/ceiling are not constants assigned to new
   data. The corrected L1 tree has .9883 balanced accuracy. L2 references must
   be recomputed from the completed task set and its finite candidate pools.
   A finite-search oracle is conditional on those pools, not a global optimum.
   See [the protocol](protocol.md).

3. **Feasible strata replace an unsupported Cartesian product.** L2 generates
   60 accepted tasks per environment, balances supported families where
   feasible, and retains evidence of rejected cases. Taxonomy-disallowed
   combinations are structural zeros. An unobserved supported stratum is
   reported separately and is not declared impossible. Failed or incomplete
   simulations cannot establish infeasibility.

4. **Measurement aliases disclose their proxy meaning.** FlowMonitor delay
   is not RLC SDU delay; transport-block SINR is not a measured reference-signal
   indication. Inputs use explicit proxy suffixes and scope notes instead of
   presenting these values as standards-compliant encoded KPM measurements.
   Unmeasured PRB utilization, O1 alarms and live RC actions are not invented.

5. **Controlled mechanisms and symptom screens are distinct.** Twenty-nine
   main L1 cases meet another necessary symptom screen, as do two prevalence
   stress cases. Main labels/scoring remain fixed. A uniform, explicitly
   post-hoc screen-exclusive sensitivity supplements the primary analysis;
   expert adjudication remains pending. Combined cases require the recorded
   cause-removal counterfactuals. See [dataset findings](l1_dataset_findings.md).

6. **Simulator control must affect the actual simulation.** Automatic BWP
   switching overrode intended slice routing in early pilots. Final generation
   and scoring pin the routing hysteresis; the early evidence is preserved.
   See [carrier-routing validity](carrier_routing_validity.md).

7. **Native serialization is part of each artifact's serving configuration.**
   The Tele artifacts lack usable GGUF chat templates. Their documented
   instruction/newline interface replaces the fallback after rendering/token
   probes. Task prompts, parsers and budgets are uniform. Historical fallback
   results remain separate, and all final L0 configurations were rerun under
   the frozen native protocol. See [serving-format validity](serving_format_validity.md).

8. **Available tiers are explicitly named for this hardware.** CPU-only and
   Apple Metal on the same M5 host are measured separately; they are not a
   24-GB discrete GPU or a cloud tier. Inference-only latency is separate from
   observed offline task latency. Energy and independent VRAM remain
   unavailable, and uncached latency simulations use separate evidence
   directories. See [reproduction instructions](reproducibility.md).

9. **Access limitations do not supply substitute results.** Public Q4 artifacts
   support the available size/control roster, but do not establish FP16
   equivalence or unrestricted reasoning ability under the fixed token caps.
   Vendor/frontier endpoints, a second host, independently labeled transfer
   data and actual human annotations remain explicitly unresolved. Adapters,
   metadata and blank forms are infrastructure, not executed experiments.
