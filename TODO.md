# TODO

Status 2026-10-05. The v1 run is done and committed as run (L1 e4a6805, L2 6fef410). The evaluation hardening is committed (main 8edba6d) and merged into `level2-v2` (3f78bbe), but nothing has been re-run with it yet. Background: `reports/response_analysis.md`.

Setup for a fresh machine: `scripts/setup.sh`. The ns-3 result cache is committed (`data/sim_cache/`, 4,485 results made on Linux), so every simulation already run (all oracle configs and all v1 answers) is a cache hit. **Run new simulations on Linux** if possible: dynamic KPIs differ slightly on macOS (`reports/level2planning/cross_machine_repro.md`), and new results would then mix platforms with the cached ones. Do not edit `sim/oran-kpm-scenario.cc`, or every cache key changes.

Rules that hold for every step: same prompt, budget and decoding for all models; parser changes re-applied to every stored reply; as-run scores reported next to the new ones. Long jobs on the laptop run as a systemd user unit with `LLAMA_ARG_CACHE_RAM=0` (see CLAUDE.md); the user decides when they start.

## 1. Re-ask replies cut off by the old token budgets (GPU)

- [ ] Finish the L2 count: `scripts/requery_truncated.py --level 2 --dry-run` (CPU, loads each model for its tokenizer). L1 is counted: 617 of 2,400 (gemma2-2b-tele 200, llama3.2-1b-tele 200, phi3.5-mini 157, phi3.5-mini-oransight 60).
- [ ] L1: `scripts/requery_truncated.py --level 1` (12 → 128 tokens; about 1–1.5 h on the GTX 1650).
- [ ] L2: `scripts/requery_truncated.py --level 2` (256 → 1024 tokens; at least the 60 cut-off JSON objects).

## 2. Re-score and re-simulate on `main` (CPU)

- [ ] `src/level1_eval.py --rescore`
- [ ] `src/level2_eval.py --phase rescore`, then `--phase simulate --models <all>` (the 9 phi3.5-mini-oransight answers that parser v2 makes valid, plus every re-asked answer that changed).
- [ ] Check that no model is marked INCOMPLETE in either report, then commit the revised results and summaries.

## 3. Level 2 v2 (branch `level2-v2`, worktree `../oran-llm-ran-control-v2`)

- [ ] Merge the revised results from `main` into `level2-v2` (same 60 questions, so v2 scores the same answers; the simulations are cache hits). In the local worktree, remove the `data/sim_cache` symlink first, since the merge now brings the tracked cache.
- [ ] `src/level2_eval.py --report` there and commit the difficulty-weighted report.

## 4. Write-up

- [ ] Results report for L1, L2 v1 (as run and revised) and L2 v2: headline tables, fine-tune vs. base with Holm, mode collapse (`top_label`), answer-format failures vs. wrong decisions.

## Later (not started)

- [ ] L1 v2 dataset: fix the UE-count leak (shared UE range for all classes, per-cell load, balanced UE-count bins, UE-count leakage baseline). See CLAUDE.md.
- [ ] L0 (ORANBench) runs for the same 12 models.
- [ ] Deferred L2 items from `reports/level2planning/plan.md`: closed loop, infeasible and multi-constraint intents, CoT variant, true-diagnosis ablation.
