# Deep read-only GitHub review, 2026-10-10

Repository: awiskar3/oran-llm-ran-control (private). Pinned remote main:
03d7df5677bfde576b6b21b4f07aa5945b1a3aba. Previous review main: 74f0ea771037b5c112b5a88cda43b48e216f3b82.

Inspected all five branch tips and PR inventory, seven new main commits, all 403
changed files by full Git diff (not the API compare's 300-file cap), 24 Claude
result JSONL files, both legacy datasets, summaries, prompt/CLI/scoring/cache
sources, strict-row reuse and new provider instructions. No remote code was
executed. Fetch retrieved objects/FETCH_HEAD only; no local branch/source update,
merge/rebase/push occurred. Mac CPU experiment continued (276 domain rows at
check). Detailed input hashes and recomputation results are in
`diagnostics/github_deep_review_20261010.json`.

## New work

- Six formerly partial Claude L1 configurations now reach 200 cases each. All
  nine configurations are complete: 1,800 answers, 40/class, unique full ID sets.
- All nine Claude L2 configurations contain 60 scored cases: 540 rows. No saved
  simulation errors. Mixed prompt counts are 428 default and 112 strict-json.
- Six complete separate strict-json answer sets: 360 answers, 112 identical
  reused strict rows with scores, 248 new rows unscored. No full strict-set success
  estimate is available. Their scored subset is non-random.
- 369 new ns-3 cache files. Full change set: 403 files, 34 outside cache.
- ChatGPT and two-model Gemini CLI run prompts were added. No corresponding
  implementation, results branch, isolation report or result files were found.

## Recomputed legacy results

These numbers apply to the **legacy 200-case L1 and 60-task L2**, not Phase 1
600/240 datasets. Model names/returned API identifiers are as recorded, not an
independent provider availability check. L2 mixes default/strict prompt variants.

| Recorded configuration | L1 accuracy (200) | L2 success (60, mixed prompts) |
|---|---:|---:|
| haiku-4.5 | 53.0% | 8.3% |
| opus-4.6 | 87.5% | 41.7% |
| opus-4.8 | 69.5% | 30.0% |
| opus-5 | 86.5% | 43.3% |
| opus-5.5 | 90.5% | 53.3% |
| sonnet-4.5 | 75.0% | 20.0% |
| sonnet-4.6 | 61.0% | 28.3% |
| sonnet-5 | 65.0% | 25.0% |
| sonnet-5.5 | 92.0% | 46.7% |

The CSV summary scores/n independently match every Claude file. All stored L1
correctness labels agree with dataset gold and saved predictions. This verifies
stored-key bookkeeping, not human validity of the benchmark key.

For L2, independently derived proposal cache keys from canonical env+knobs and
scenario source hash; every one of 469 valid proposals has cached evidence (409
unique cache records), while 71 invalid proposals use the baseline failure rule.
Recomputed summary, harm, value, met, success, robust and floored gain for all
540 rows: **zero missing cache entries and zero score mismatches**. No expensive
simulation was run. Legacy cache provenance omits binary/build/ns-3/NR/host identity,
so this is cached calculation consistency, not independent simulator reproduction.

## Comparability and validity findings

1. Legacy datasets/identities differ from corrected Phase 1. Small supported L2
   strata contain 1 congestion-delivery, 2 interference-delay and 3 slice-delay
   tasks. These cannot support strong per-stratum claims.
2. Original L2 summary mixes default and strict prompts. The strict subset is
   selected by run order, not randomized; differences cannot be attributed to
   prompt wording from this mixed comparison. Separate full strict sets still
   need the 248 unscored proposals scored before full comparisons.
3. CLI cap is flagged, not enforced: 240/1,800 L1 and 44/540 original L2 replies
   exceed the recorded caps (128/1024). Separate strict sets have 10/360 over-cap
   replies. Their entire answers are retained, unlike capped local inference.
4. Thinking off is requested, but actual thinking is nonzero in 143 L1 rows and
   120 original L2 rows (5.5 configurations); 116 separate strict rows also use
   thinking. These should be explicitly reasoning configurations, not reported
   as equivalent to deterministic no-thinking local controls.
5. CLI defaults sampling and adds generic harness context. `_run` retries errors/
   quota interruptions for up to six hours; recorded request wall-clock includes
   retry waits. Maximum observed L1/L2 latencies exceed 38,000 seconds. These are
   not isolated inference efficiency or end-to-end task latency measurements.
6. Rows report stable modelUsage-derived API IDs per file; no fallback model ID
   appeared in inspected records. Full CLI/build/provider identities and actual
   command-level source/protocol receipts are weaker than Phase 1's frozen scheme.
7. Source changes append an opt-in strict ending and prompt tags, but the resume
   mechanism still keys existing answers by ID. Keep separate output directories
   and require dataset/protocol identity rather than relying on matching IDs.

## Branch status and next actions

- main advanced independently to 03d7df5; our worktree remains phase1-benchmark.
- phase1-gpu-handoff is unchanged at 32f4bc49; gpu-v3 release remains available.
- awiskar-v1-knob-work and level2-v2 tips date October 2 and 5; no newer commits.
- revised-l1-l2-results remains 2001bcb. No open/closed PRs were returned.
- No corrected Phase 1 GPU raw results are present on inspected branches. This
  does not establish whether remote runs are currently complete but unpushed.
  The separate Downloads transfer remains validated partial gpu-v1 evidence.

Preserve these records as useful legacy/CLI supplementary experiments. Do not
import them into corrected Phase 1 primary files or reuse answers by overlapping
IDs. Finish strict-set simulation separately on its declared simulator and keep
prompt variants distinct. Use explicit reasoning/cap/sampling/context disclosures;
controlled comparable Phase 1 frontier results still require the new dataset and
appropriate protocol/resource access. Our six domain/base comparisons remain the
central primary study. Return completed assigned gpu-v1/v3 raw outputs and fix
CUDA evidence compatibility before final import; independent Mac CPU work continues.

Primary evidence links:
- [New commit history](https://github.com/awiskar3/oran-llm-ran-control/compare/74f0ea771037b5c112b5a88cda43b48e216f3b82...03d7df5677bfde576b6b21b4f07aa5945b1a3aba)
- [Pinned L1 summary](https://github.com/awiskar3/oran-llm-ran-control/blob/03d7df5677bfde576b6b21b4f07aa5945b1a3aba/results/level1/summary.csv)
- [Pinned L2 summary](https://github.com/awiskar3/oran-llm-ran-control/blob/03d7df5677bfde576b6b21b4f07aa5945b1a3aba/results/level2/summary.csv)
- [CLI implementation](https://github.com/awiskar3/oran-llm-ran-control/blob/03d7df5677bfde576b6b21b4f07aa5945b1a3aba/src/oranllm/llm.py)
- [Strict result directory](https://github.com/awiskar3/oran-llm-ran-control/tree/03d7df5677bfde576b6b21b4f07aa5945b1a3aba/results/level2_strict)
