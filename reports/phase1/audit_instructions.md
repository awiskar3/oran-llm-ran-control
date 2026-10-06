# L0 human audit

Two independent annotators must review `data/phase1/audit/items.jsonl` and fill their own `rater1.csv` or `rater2.csv`. There are 40 items per difficulty, sampled with seed 1234 from the frozen 450-item evaluated subset.

Record `correct`, `wrong`, or `ambiguous`; record the correct 0-based option where determinate, a specification section/version or authoritative evidence, and notes. The supplied benchmark answer is a claim to verify, not ground truth. Do not consult model answers, the other rater, or automated model annotations. Flag outdated versions, unclear wording, multiple defensible options, and unsupported generated statements. Preserve independent first-pass files. Adjudicate disagreements separately with evidence and retain both original decisions.

Run `.venv/bin/python scripts/phase1_audit.py --analyze` after both files contain actual human annotations. The script refuses blank/incomplete forms. It reports agreement, kappa, and the conservative union of flagged items with a Wilson interval. This union is an upper-bound screening rate, not an adjudicated error rate. Report each rater's wrong/ambiguous rates separately and use an adjudicated audit file for the final item-error estimate. Publish L0 scores for the full evaluated subset and excluding flagged sampled items, retaining unaudited questions and disclosing that only 120 of 450 were audited. Do not claim the remaining 330 were human-validated.

Human annotation remains pending; no generated annotations are supplied.
