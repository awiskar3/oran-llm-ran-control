# L1 frontier pilot: can a stronger model diagnose the KPM reports?

*2026-10-07. A pilot, not a benchmark row. **Not a clean test:** the test-takers received project context (see Contamination). The clean run goes through `level1_eval.py` with the Claude API backend (`AnthropicModel` in `src/oranllm/llm.py`, `claude-*` keys in `configs/models.yaml`).*

## Contamination

The Claude Code subagents were not blank test-takers. Each one started with the Claude Code system prompt, the repo's `CLAUDE.md` and the user's memory index loaded into its context, plus tools and an unlimited reasoning budget. `CLAUDE.md` describes the L1 classes and the UE-count leak, including the UE-count range per class. So these scores show at most that the task can be solved with that knowledge; they are not comparable with the local-model rows and must not be reported as frontier results.

## Setup

- **Items:** 40 of the 200 L1 scenarios, seeded draw (`random.Random(7)`), 4 per class × cell count (8 per class, half 2-cell and half 3-cell).
- **Prompt:** exactly `level1_eval.build_prompt` (the direct prompt the 12 local models got), concatenated into one file.
- **Test-takers:** Claude Opus, Sonnet and Haiku, each as a Claude Code subagent that was told to read only that file and answer from its own reasoning, with no code, no web and no other files. The answer key was never in that file. Each transcript was checked afterwards: every agent read only the prompt file and wrote only its answer file.
- **Files:** `results/level1/frontier_pilot/` (`key.json`, `answers_*.json`); scorer `scripts/score_frontier_pilot.py`.

## Results (same 40 items)

| Model | Correct | Accuracy |
|---|---|---|
| Claude Opus | 40/40 | 1.000 |
| Claude Sonnet | 40/40 | 1.000 |
| Claude Haiku | 33/40 | 0.825 |
| Decision tree (full set, 5-fold CV) | | 0.970 |
| qwen2.5-7b (best local model) | 13/40 | 0.325 |
| the other 11 local models | 4–8/40 | 0.10–0.20 |

Haiku's errors: 6 of 8 `slice_imbalance` items called `congestion`, and 1 `interference` item called `normal`. Opus and Sonnet made none.

The cues the agents described match the class definitions in the prompt: loss and delay on both slices (congestion) vs. on one slice (slice imbalance), very low RSRP/SINR (coverage), neighbour RSRP close to serving RSRP (interference), everything clean (normal). None mentioned UE count.

## What this means

- **Indicative only (contaminated, see above): L1 looks solvable from the report by an LLM.** If the clean API run confirms it, the near-chance scores of the 12 local models are a property of those models, not of a broken prompt or unreadable data, which would answer the main review risk in `phase1_benchmark_plan.md` §0.2.
- **L1 v1 may be at the ceiling for frontier models.** Two of three scored 100% here; if that holds in the clean run, L1 v1 cannot rank strong models. L1 v2 needs harder items: the severity ladder and borderline cases near the `symptoms_match` threshold, mixed causes (plan §2.2).
- Consistent with the literature: on TeleLogs RCA, small models are at chance and frontier models reach 0.7–0.86 (`docs/literature.md`).

## Caveats

- **Not the same conditions as the v1 run.** The agents could reason at length before answering. The local models answered in direct mode with a 12 (later 128) token budget, greedy decoding. This is closest to a CoT or reasoning-model row. The uniform-eval rule means a paper row must use the same prompt, budget and decoding, through `level1_eval.py` with an API backend.
- **n = 40.** Wilson 95% CI for 40/40 is [0.91, 1.00]; for 33/40 it is [0.68, 0.91].
- **The UE-count leak is still in the data.** The agents did not report using it, but it cannot be ruled out.
- **L2 was not piloted.** Each answer needs a new ns-3 simulation.
