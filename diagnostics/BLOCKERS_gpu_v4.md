# gpu-v4 blockers (collaborator GTX 1650 laptop)

| date | key(s) | level | blocker |
|---|---|---|---|
| 2026-10-10 | qwen3-8b, gemma3-4b, tele-llama3-8b, llama3-8b | L1 (tele-llama3-8b, llama3-8b) and L2 (all four) | GGUF not on this laptop; ~17 GB needed, 19 GB free disk. Laptop owner chose to skip downloads for now. Not started, nothing partial. |
| 2026-10-10 | llama3.2-1b-tele, gemma2-2b-tele (and, once downloaded, tele-llama3-8b) | L2 (and L1 for tele-llama3-8b) | **llama-server refuses to start with the frozen Tele template under the worker's forced debug logging.** See `TELE_TEMPLATE_BLOCKER.md`. Needs a reviewed worker release; not fixable here without editing frozen files. |
| 2026-10-11 | phi3.5-mini-oransight | L2 | **Stopped deliberately at 11/240 by the laptop owner to save time** (queue log says "full run FAILED"; it was a SIGTERM, not a crash). The model degenerates into digit/word salad up to the 1024 cap whenever the prompt exceeds ~2k tokens (all L2 prompts are 1.3k–4.5k): 10/10 full-run rows and the long smoke prompt hit the cap with no JSON. The Mac's L1 v2 run of the same artifact shows the same: every reply with prompt 2462–3595 tokens is salad, every reply with prompt 1217–1938 is normal. Partial bundle: `returns/gpu-v4/phi3.5-mini-oransight_l2_ngl16_PARTIAL.tar.gz` (11 rows, all valid JSONL). Can be resumed at NGL16 if the owner wants the full 240. |
| 2026-10-11 | tele-llama3-8b | L1, L2 | Not downloaded: would hit the Tele template blocker; owner chose to save time. |
| 2026-10-11 | llama3.2-1b-tele, gemma2-2b-tele | L2 | **Resolved by documented exception:** run with log verbosity 3 via `worker_televerb3.py` (see `TELE_VERBOSITY_EXCEPTION.md`), after the main queue. Pending repository-owner review. |
| 2026-10-11 | tele-llama3-8b | L1, L2 | **Re-added by the laptop owner:** downloaded by stage 2, run via the verbosity-3 exception after the main queue (supersedes the earlier "not downloaded" line). |
| 2026-10-11 | llama3.2-1b-tele, gemma2-2b-tele, tele-llama3-8b | L1/L2 | verbosity-3 exception fails the frozen CUDA evidence check (evidence lines need verbosity 4, which breaks the Tele template); see TELE_VERBOSITY_EXCEPTION.md |
| 2026-10-13 | Tele models | L1/L2 | RESOLVED: repository owner delegated the evidence rule; Tele runs use nvidia-smi-process-vram-v1 (TELE_VERBOSITY_EXCEPTION.md) |
