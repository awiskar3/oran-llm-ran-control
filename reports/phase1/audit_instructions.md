# L0 human audit

Two independent annotators must review `data/phase1/audit/items.jsonl` and fill their own `rater1.csv` or `rater2.csv`. There are 40 items per difficulty, sampled with seed 1234 from the frozen 450-item evaluated subset.

Record `correct`, `wrong`, or `ambiguous`; record the correct 0-based option where determinate, a specification section/version or authoritative evidence, and notes. The supplied benchmark answer is a claim to verify, not ground truth. Do not consult model answers, the other rater, or automated model annotations. Flag outdated versions, unclear wording, multiple defensible options, and unsupported generated statements. Preserve independent first-pass files. Adjudicate disagreements separately with evidence and retain both original decisions.

Run `.venv/bin/python scripts/phase1_audit.py --analyze` after both files contain actual human annotations. The script refuses blank/incomplete forms. It reports agreement, kappa, and the conservative union of flagged items with a Wilson interval. This union is an upper-bound screening rate, not an adjudicated error rate. Report each rater's wrong/ambiguous rates separately and use an adjudicated audit file for the final item-error estimate. Publish L0 scores for the full evaluated subset and excluding flagged sampled items, retaining unaudited questions and disclosing that only 120 of 450 were audited. Do not claim the remaining 330 were human-validated.

Human annotation remains pending; no generated annotations are supplied.

The analyzer checks the material/source manifest and rejects inconsistent verdict/option combinations. For `correct`, supply the benchmark's 0-based option. For `wrong`, give a different defensible listed option when one exists; leave the option blank and explain the defect in evidence/notes if no listed option is defensible. Do not convert an erroneous premise into an ambiguous judgment solely to fill the option field. Two raters proposing different corrected options require adjudication even if both wrote `wrong`. Constant unanimous ratings produce an undefined kappa (`null`), not an invented agreement statistic.

After complete independent ratings, fill the generated `adjudication.csv` for every disagreement, preserving first-pass files. A partial adjudication file leaves the final item-error estimate pending. Complete adjudication (or unanimous determinate ratings without disagreements) yields separate final wrong/ambiguous proportions and Wilson intervals. For all 19 available model configurations, run:

```sh
.venv/bin/python scripts/phase1_audit.py --analyze \
  --results results/phase1/l0_v4 \
  --additional-results results/phase1/l0_controls_v4
```

The sensitivity table continues to use the conservative union of initial flags for every model; adjudication does not change the benchmark answer key or give model-specific alternate credit.

Before distributing the forms, run `.venv/bin/python scripts/phase1_audit.py --validate-materials`. This checks the exact 120-item seeded sample, source/material hashes, difficulty quotas and both form memberships, and records `reports/phase1/audit_materials_validation.json`. Blank verdicts remain pending; material validation supplies no human judgments or audited model scores. Final postprocessing repeats this check.
