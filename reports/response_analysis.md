# Response analysis of the v1 run, and evaluation hardening (parser v2)

Date: 2026-10-05. Input: the 12-model v1 run (`results/level1/`, commit e4a6805; `results/level2/`, commit 6fef410), 2,400 L1 replies and 720 L2 replies. Goal agreed with the user: read how the models actually answer, then make each evaluation round more robust than the last. Rules for every change: it applies to all models alike, it is re-scored from the stored replies, and the report shows the as-run score next to the new one.

## Level 1: how the models answer

Every reply falls into one of four shapes:

| Shape | Replies | Example | Models |
|---|---|---|---|
| bare label | 1,942 | `slice_imbalance`, `Coverage`, `normal \n` | most models |
| sentence naming one label | 290 | `The network state that best explains this report is "normal".` | llama3.2-1b-tele, gemma2-2b-tele |
| preamble cut off at 12 tokens | 110 | `Based on the E2SM-KPM report, the` | gemma2-2b-tele |
| degenerate output | 58 | `505005005555`, `\nO-RAN RAN RAN RAN R` | phi3.5-mini-oransight |

Findings:
- **The v1 parser was right on every reply.** No reply named more than one label, so "earliest mention wins" never had to break a tie.
- **None of the speculative aliases was ever used** (`coverage hole`, `cell edge`, `overload`, `intercell interference`, ...).
- **Mode collapse is the main L1 behaviour.** Four models give one label to every sample (qwen2.5-7b-oransight and llama3.2-1b-tele: `normal`; qwen3-4b: `slice_imbalance`; phi3.5-mini-oransight: `coverage` on every parseable reply), and three more to 90–99% (gemma2-2b, llama3.1-8b-oransight, qwen2.5-7b). Their 0.200 accuracy is the share of that class, not diagnosis.
- **All 200 gemma2-2b-tele replies used the full 12-token budget**, including the 90 that happened to name a label early. Its score measures format compliance more than diagnosis.

## Level 2: how the models answer

| Outcome | Answers | Cause |
|---|---|---|
| valid | 403 | |
| no JSON object at all | 147 | gemma2-2b-tele and llama3.2-1b-tele echo the prompt; phi3.5-mini-oransight emits digit strings; llama3.1-8b-oransight explains for 256 tokens and never reaches the JSON |
| JSON object cut off | 60 | the 256-token budget ends inside the object (llama3.1-8b-oransight 24, llama3.2-1b 20, phi3.5-mini-oransight 16) |
| complete object, invalid JSON | 11 | JavaScript expressions in made-up keys (llama3.2-1b); a junk line `_id: "1234567890"` (phi3.5-mini-oransight) |
| parsed, rejected by the validator | 99 | problems: made-up keys (78, nearly all llama3.2-1b), power offsets as a matrix (24) or above 0 dB such as `[-6, 0, 6]` (18), over the 120 MHz budget (25), 60/70/110 MHz carriers (9), < 8 PRBs (9), power out of range (2) |

Findings:
- **Made-up keys** are common in llama3.2-1b (`constraints`, `schedulerConstraints`, `PRBs`, `bandwidthBand1 + bandwidthBand2`): it copies the constraint text into the JSON.
- **Copying the prompt's example.** phi3.5-mini-oransight answers `{"totalTxPower": 40, "bandwidthBand1": 40}`, the example in the prompt, verbatim.
- **v1 parser bug, no effect on v1 scores.** For a cut-off reply, v1 skipped the unclosed outer object and returned a nested object instead, e.g. `{"bandwidthBand1 + bandwidthBand2": 120, "PRBs": ...}` from inside a made-up `constraints` key. That gave 26 llama3.2-1b answers a misleading "unknown knob" problem; all were invalid anyway.
- Every value error is a genuine violation of the stated constraints; none is a units or formatting problem the parser should forgive.

## Changes (parser v2, applied to both levels)

**L1 (`src/level1_eval.py`, `parse_reply`)**
- Whole-word matching on lower-cased text with `_`/`-` as spaces, so `Slice-Imbalance` matches but `abnormal` is not `normal`.
- A first line that is just a label is the answer (`exact`).
- Negated mentions (`not congestion`, `rather than congestion`) are skipped.
- Several different labels: the single quoted/bold one wins (`quoted`), otherwise the answer is `ambiguous` (invalid) instead of crediting the earliest one. An echoed class list therefore no longer scores.
- Aliases cut to spelling variants (`congested`); the unused synonyms were removed.
- Each row records `parse` (exact / mention / quoted / ambiguous / none / empty) and `parser` = 2.

**L2 (`src/level2_eval.py`, `parse_answer`)**
- **Made-up keys are ignored** (listed in `ignored_keys`), as decided with the user. An answer whose keys are all made up is still invalid.
- Only top-level objects are candidates; an object holding a knob wins over earlier ones without.
- Common JSON slips are repaired (trailing commas, `True`/`None`, single quotes).
- A complete object that still does not parse has its top-level knob pairs **salvaged**. A knob whose value can't be read (e.g. a matrix) is kept as unreadable, so the answer stays invalid.
- A cut-off object is still no answer (`JSON object cut off`).
- New flags: `parse` (json / repaired / salvaged), `copies_example`.
- Values are never guessed: out-of-range values stay invalid.

**Both evaluators**
- `--rescore` (L1) / `--phase rescore` (L2) re-parse stored replies; the first rescore keeps the as-run verdict (`asrun_*` / `asrun`), and the report adds an "as run vs. current parser" table.
- A partial run is marked `INCOMPLETE` in the report and left out of the paired tests (v1 silently dropped unscored L2 rows).
- Holm-adjusted p-values next to each McNemar p (six fine-tune/base pairs per level).
- New columns. L1: `acc_valid` (accuracy among parseable answers), `top_label` (share of the most frequent answer, i.e. collapse). L2: `ignored_keys`, `salvaged`, `copies_example`, and `cut_off` from the next run on.
- Every new row stores `completion_tokens`, `finish_reason` and `max_tokens`, so cut-off replies are visible directly.
- Regression tests from real replies: `.venv/bin/python -m unittest discover tests` (16 tests).

## Effect on the v1 scores (dry run on copies; committed results untouched)

- **L1:** 0 of 2,400 predictions change. The as-run L1 numbers stand.
- **L2:** 711 of 720 answers are unchanged, including all 403 previously valid answers, which keep identical knobs. 9 phi3.5-mini-oransight answers become valid (valid 0.083 → 0.233): 8 are the prompt's example salvaged from the `_id` junk object, 1 is a real answer with a stray `_` line. Their success needs 9 re-simulations.
- With Holm correction over the six pairs, no L1 or L2 fine-tune/base difference is significant except phi3.5-mini → oransight in L2 (p = 0.002, Holm p = 0.012; computed on the as-run scores). gemma2-2b-tele in L1 is borderline (Holm p = 0.052).

## Larger token budgets (step 3, not run yet)

The budgets are raised to 128 tokens for L1 and 1024 for L2 (`MAX_TOKENS_DIRECT`, `MAX_TOKENS`). Only replies that used the whole old budget can change under greedy decoding; `scripts/requery_truncated.py` finds them with each model's tokenizer and re-asks only those. Counts per model: see the table below.

**L1** (counted 2026-10-05, 12-token cap):

| Model | Replies that hit the cap |
|---|---|
| gemma2-2b-tele | 200 |
| llama3.2-1b-tele | 200 |
| phi3.5-mini | 157 (label on the first line, then an explanation; its label cannot change) |
| phi3.5-mini-oransight | 60 |
| the other 8 models | 0 |
| **total** | **617 of 2,400** |

**L2** (256-token cap): not counted yet; the count was stopped at the user's request. At least the 60 cut-off JSON objects will be re-asked.

## Still to do (on the user's go)
1. Re-ask the cut-off replies (`scripts/requery_truncated.py --level 1|2`), then `src/level1_eval.py --rescore` and `src/level2_eval.py --phase rescore` followed by `--phase simulate` for all models.
2. Port parser v2 and the report changes to the `level2-v2` branch, then score v2 on the same answer set.
