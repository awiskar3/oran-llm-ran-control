# Phase 1 collaborator returns: notes for Awiskar (updated 2026-10-17)

Branch `phase1-gpu-results-adhyadesh`. All runs below are finished and pushed. Nothing here is scored: L1
`correct` is the frozen parser's verdict, and L2 "valid" only means the proposal parses and stays within the knob
rules. **Please simulate every L2 file and evaluate L1/L2 as usual.**

## What is here

| Group | Where | Runs |
|---|---|---|
| Local GGUF models (gpu-v4, standard rules) | `returns/gpu-v4/*.tar.gz` (+ `.sha256`, `.files.sha256`) | L2: qwen2.5-7b, qwen2.5-7b-oransight, gemma2-2b, gemma2-2b-oransight, llama3.1-8b, llama3.1-8b-oransight, llama3-8b, phi3.5-mini, llama3.2-1b, phi4-14b; L1: llama3-8b, phi4-14b |
| Tele models (gpu-v4 + documented exception) | `returns/gpu-v4-tele-verb3/*.tar.gz` | L2: llama3.2-1b-tele, gemma2-2b-tele, tele-llama3-8b; L1: tele-llama3-8b |
| phi4-mini (collaborator addition, not in the handoff) | `returns/gpu-v4-phi4mini/*.tar.gz` | L1 + L2: phi4-mini |
| Claude via Claude Code CLI | `claude-cli-v1/l1/`, `claude-cli-v1/l2/` (see its README) | L1 + L2: claude-sonnet-5.5-cli, claude-opus-4.6-cli |
| Partial (not completed evaluations) | `returns/gpu-v1/gemma3-12b_l1_ngl16_PARTIAL.*`, `returns/gpu-v4/phi3.5-mini-oransight_l2_ngl16_PARTIAL.*` | gemma3-12b L1 17/600; phi3.5-mini-oransight L2 11/240 |

Index of every bundle: `returns/RETURNS.md`. Each bundle has raw JSONL, meta, receipt, hardware profile, frozen
manifest, server logs/runtime.json, every smoke attempt (failed ones included) and per-file checksums.

| Model | L1 correct (600) | L2 valid (240) |
|---|---|---|
| qwen2.5-7b / -oransight | — | 213 / 216 |
| gemma2-2b / -oransight / -tele | — | 204 / 211 / 240 (see flag 2) |
| llama3.1-8b / -oransight | — | 172 / 71 |
| llama3-8b / tele-llama3-8b | 182 / 116 | 142 / 151 |
| phi3.5-mini | — | 165 |
| phi4-14b (ngl12 L1, ngl10 L2) | 290 | 118 |
| phi4-mini (ngl99) | 118 | 45 |
| llama3.2-1b / -tele | — | 0 / 0 (see flag 1) |
| claude-sonnet-5.5-cli | 568 | 234 |
| claude-opus-4.6-cli | 523 | 236 |

## Rule changes and exceptions (please accept or reject explicitly)

1. **Tele models: log verbosity 3 + nvidia-smi GPU proof** (rule `televerb3-smi-v1`, evidence
   `nvidia-smi-process-vram-v1`). The frozen Tele template crashes llama-server at the worker's forced verbosity 4,
   and at verbosity 3 llama.cpp 7fe450e19 does not print the offload log lines. GPU use is proven by `nvidia-smi`
   process-VRAM samples matched to each launch's exact command line (1.5k–6.3k samples per run, 1.2–3.3 GB).
   You delegated this rule on 2026-10-13. Details: `diagnostics/TELE_VERBOSITY_EXCEPTION.md`,
   `diagnostics/TELE_TEMPLATE_BLOCKER.md`. Receipts state `log_verbosity: 3` and the rule; importers must accept
   them as this exception. Everything else (prompts, template, decoding, NGL, context, threads) is unchanged.
2. **Claude CLI runs** (`claude-cli-v1/README.md`): same isolation as the Claude runs on main (fresh empty temp
   directory per question, empty system prompt, no tools/skills/settings/MCP/session). An isolation probe confirmed
   no repository code, files, CLAUDE.md or memory reach the model. Not controllable through the CLI: temperature,
   seed, max_tokens (over-budget replies kept and flagged), and ~500 hidden thinking tokens on L2. Report apart
   from the local models. Old 200-case Claude results on main stay separate.
3. **Scope cut by the laptop owner for time** (`diagnostics/SCOPE_CUT_20261010.md`): qwen3-4b, qwen3-4b-thinking,
   qwen3-8b, gemma3-4b, gemma3-12b were not run (gemma3-12b L1 kept as a 17/600 partial). phi4-14b was later run
   after all (L1 + L2, standard gpu-v4 worker and rules).
4. **phi4-mini added** (Phi-4-mini-instruct, unpaired general reference, not in the gpu-v4 handoff):
   `diagnostics/worker_phi4mini.py` adds one in-memory spec/registry entry (bartowski GGUF, pinned revision and
   sha256) and otherwise runs the unmodified frozen worker on a fresh snapshot (`worker/gpu-v4-phi4mini`, manifest
   check passes). Details: `diagnostics/PHI4MINI_ADDITION.md`. Accept or drop it as you see fit.

## Data-quality flags (genuine model behaviour, not run errors)

1. **llama3.2-1b and llama3.2-1b-tele: 0/240 valid.** Base: 119 replies hit the 1024-token cap, 111 give
   `cellPowerOffsets` as nested lists (e.g. `[[-20,0,0],...]`), 9 were salvaged strings. Tele: no reply contains a JSON object
   (75 hit the cap). Same prompt/budget as everyone; no parser change was made.
2. **gemma2-2b-tele: 240/240 valid but nearly constant.** Only 21 distinct proposals; one identical setting
   (40+40 MHz, numerology 0/0, RR, 40 dBm) for 99 tasks. Validity says nothing about intent here; the simulation
   will show it.
3. **llama3.1-8b-oransight: 71/240 valid.** 98 exceed the 120 MHz total bandwidth, 47 contain no JSON at all;
   its base is 172/240.
4. **phi3.5-mini-oransight: stopped at 11/240.** It degenerates into word salad whenever the prompt exceeds ~2k
   tokens (all L2 prompts are 1.3k–4.5k); the Mac's L1 v2 run of the same file shows the same pattern. Resumable
   at NGL16 if wanted (~7.5 h). `diagnostics/BLOCKERS_gpu_v4.md`.
5. **Most common invalid reason overall:** total bandwidth over 120 MHz. qwen2.5-7b also picks
   `bandwidthBand2` = 70 MHz, which is not an allowed value (18 tasks);
   phi3.5-mini gives `cellPowerOffsets` outside [-20, 0] dB (45) or 110 MHz for `bandwidthBand2` (14).

6. **phi4-14b L1: 290/600 (48%), 0/120 on interference** (normal 106, coverage 73, slice_imbalance 80,
   congestion 31). L2: 118/240 valid; 98 invalid answers give positive `cellPowerOffsets` (e.g. `[0, 3]`, outside
   [-20, 0] dB), 19 exceed 120 MHz total bandwidth. All 240 replies parse as JSON; none hit the token cap.
7. **phi4-mini L2: 45/240 valid.** Most invalid replies give lists for scalar knobs (e.g. a list such as
   `[40, 40, 40]` for a bandwidth, numerology or `totalTxPower`), which the frozen parser cannot read. Same prompt and parser as everyone.
8. **phi4-14b runs were interrupted** (L1: two pauses by the laptop owner; L2: a suspend and a reboot). Each
   resumed at the same NGL from the next unanswered task; no answer was repeated or changed (log: `diagnostics/gpu_queue.out`).

## Simulator / dataset realism (for the limitations section; nothing was changed)

Reviewed `sim/oran-kpm-scenario-v2.cc` and `sample_v2()` in `src/oranllm/scenarios.py` of the gpu-v4 snapshot.
No bug found that invalidates paired fine-tune-vs-base comparisons, but a reviewer will likely raise:

- **Not 3GPP-valid at 28 GHz (FR2):** congestion / slice_imbalance use 2–3.5 MHz carriers with numerology 0, and
  severe "normal" uses 10 MHz with numerology 1. FR2 channels are >= 50 MHz with 60/120 kHz SCS (TS 38.101-2);
  15/30 kHz SCS is FR1 only. Numerology 4 (240 kHz, URLLC default) is SSB-only in FR2-1, not data.
- **Slices on separate carriers** (URLLC carrier 1, eMBB carrier 2), so "slice imbalance" is a narrow carrier,
  not PRB partitioning within one carrier.
- **URLLC offered load (18–24 Mbps) exceeds eMBB (15–20 Mbps)**; real URLLC is usually low-volume.
- **Static 0.5 s snapshot:** no shadowing, no handover, channel condition never updated; real KPM periods are
  seconds to minutes.
- **Textbook-clear classes:** normal/congestion/slice_imbalance place UEs 3–5 m from a 46 dBm gNB, coverage puts
  them 160–190 m away at 20–24 dBm, interference uses 30–50 m inter-site distance, and `symptoms_match` keeps only
  clear cases. Frontier models are near the ceiling (Sonnet 5.5 95%, Opus 4.6 87%; on main's old set 92% / 88%).
  Most of their errors are interference. Consistent with literature (frontier >= 90% on fault diagnosis in
  arXiv 2608.21021; small untuned models near chance on TeleLogs, arXiv 2507.21974), but L1 should be framed as a
  controlled, idealised test rather than field diagnosis.
- **Good:** offered traffic and UE counts are balanced across classes (fixes the v1 UE-count leak); configuration
  and distances are hidden from the model.
