# gpu-v1 gemma3-12b L1: interruption diagnosis and resume (2026-10-10)

State found on 2026-10-10 13:55 +0545, before anything was started:

- No worker or llama-server process running; GPU idle (6 MiB used).
- `worker/gpu-v1/results/phase1/gpu_worker/gpu-v1/ngl16/l1/gemma3-12b.jsonl`: 17 rows, 17 unique IDs,
  no `error` rows, last write 2026-10-09 07:52 +0545. Final line is complete JSON.
- Smoke (2/2) passed on 2026-10-09 with receipt `evidence_rule: cudafix-v1` (16/49 layers, CUDA0 2739.88 MiB).
- Last server log (`server_logs/20261009T020016782948Z/llama-server-gemma3-12b.log`) ends with
  `Received second interrupt, terminating immediately.` right after a normal prompt start: a manual
  SIGINT (Ctrl-C) stop, not an OOM, transport error, evidence rejection or hardware failure.

Resume: same frozen worker, same reviewed wrapper `diagnostics/worker_cudafix.py` (unchanged), same GGUF
(`~/llm/models/google_gemma-3-12b-it-Q4_K_M.gguf`), same server (`~/phase1-llama-cpp/build/bin/llama-server`,
7fe450e19), `--ngl 16`, threads 6 (worker default), same output directory, and the same environment as
`diagnostics/run_l1_overnight.sh` (`LLAMA_ARG_LOG_VERBOSITY=4`, `LLAMA_ARG_CACHE_RAM=0`). Only the full-run
command of that script is re-issued (see `run_v1_gemma` in `diagnostics/run_gpu_queue.sh`): re-running the
smoke step would rewrite the already-valid smoke receipt. The evaluator's resume skips the 17 completed IDs.
Nothing from this run is copied into gpu-v4.
