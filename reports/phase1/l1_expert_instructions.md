# L1 independent expert review

Status: materials validated; both human annotation sets pending. This supplements the simulator-mechanism gold labels and does not replace them.

The versioned packet is `data/phase1/l1_expert_audit_v1`. It contains 150 main cases (30 per intended class, including all 29 necessary symptom-screen overlaps) and two borderline cases whose necessary screen is lost after display rounding. Selection is deterministic and deliberately targeted. Neither disagreement rates nor error rates in this sample estimate population label-error prevalence.

Give each of two independent NR/RAN experts `blind_items.jsonl`, these instructions, and their own `rater1.csv` or `rater2.csv`. Do not give them `private_reference.jsonl`, model predictions, the other rater's work, or source IDs before independent first-pass annotations are sealed. The blind items reproduce the model-visible prompt exactly, using opaque audit IDs. The reference key remains available for a subsequent mechanism-aware review.

For every item, enter:

- `diagnosis`: `normal`, `congestion`, `coverage`, `interference`, `slice_imbalance`, or `indeterminate`.
- `plausible_causes`: semicolon-separated unique labels from the five-class taxonomy. A definite diagnosis must also appear here. This may be empty for an indeterminate diagnosis.
- `confidence`: integer 1–5, where 1 means very uncertain and 5 means very confident.
- `well_posed`: `yes`, `no`, or `uncertain`, indicating whether the displayed information supports a defensible single diagnosis.
- `rationale`: evidence from the displayed measurements, missing information, and any plausible competing mechanisms.

Use normal for a healthy displayed network, congestion for exhausted service capacity relative to offered load, coverage for weak serving radio conditions, interference for degraded SINR consistent with competing radio energy, and slice imbalance for unequal resource allocation relative to slice demand. These are hypotheses to assess from the report, not a requirement to reproduce the generator's symptom thresholds. Legitimate insufficient information should be marked indeterminate. Flow delay and occupancy fields are simulator proxies; the report is not a live E2AP, RLC-delay, or deployed RIC trace. Do not assume hidden settings are observable.

Preserve each first-pass CSV with its SHA256, date, reviewer expertise, and conflicts/independence statement before discussion. Run `.venv/bin/python scripts/phase1_l1_expert_materials.py --validate` to check membership and schema. Once both files are fully annotated, run the same command with `--analyze` for diagnosis agreement, Wilson uncertainty, and Cohen's kappa. Kappa can be undefined for constant annotations. These are targeted-sample inter-rater agreement statistics, not an adjudicated truth set. No agreement results are currently available.

After sealing both independent passes, reveal the private key for a separate adjudication meeting. Preserve disagreements, explanations, and the distinction between an identifiable controlled mechanism and a diagnosis justified by the displayed telemetry. Record any consensus in a new versioned adjudication file with both original judgments and the reason; never overwrite the first-pass CSVs or primary dataset. Any subsequent sensitivity must apply one explicit, model-independent adjudicated inclusion/label rule to all configurations and remain supplemental to the frozen primary results. Human review cannot be completed by this automation.

The preparation script refuses changed protected materials and preserves existing human forms on resume. Its manifest records source, dataset, prompt implementation, material hashes, and sampling seeds. The private reference contains simulator configuration and intended labels and must remain separate from the blinded distribution.
