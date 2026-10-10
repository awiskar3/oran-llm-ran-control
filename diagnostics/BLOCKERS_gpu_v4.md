# gpu-v4 blockers (collaborator GTX 1650 laptop)

| date | key(s) | level | blocker |
|---|---|---|---|
| 2026-10-10 | qwen3-8b, gemma3-4b, tele-llama3-8b, llama3-8b | L1 (tele-llama3-8b, llama3-8b) and L2 (all four) | GGUF not on this laptop; ~17 GB needed, 19 GB free disk. Laptop owner chose to skip downloads for now. Not started, nothing partial. |
| 2026-10-10 | llama3.2-1b-tele, gemma2-2b-tele (and, once downloaded, tele-llama3-8b) | L2 (and L1 for tele-llama3-8b) | **llama-server refuses to start with the frozen Tele template under the worker's forced debug logging.** See `TELE_TEMPLATE_BLOCKER.md`. Needs a reviewed worker release; not fixable here without editing frozen files. |
