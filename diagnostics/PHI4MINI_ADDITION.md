# Phi-4 models added on 2026-10-14

**phi4-14b (Phi-4, 14B)** is part of the gpu-v4 handoff (L1 and L2). It was dropped for time on 2026-10-10 and
re-added by the laptop owner on 2026-10-14. It runs through the normal gpu-v4 queue with no change.

**phi4-mini (Phi-4-mini-instruct, 3.8B) is NOT part of the gpu-v4 handoff.** The laptop owner added it on
2026-10-14 as an extra general reference (Awiskar delegated run decisions on 2026-10-13). It replaces a request
for Phi-2, which was not run: Phi-2 has a 2,048-token context, while most L2 prompts and half the L1 prompts plus
their reply budget are longer, and it is a base model without a chat template.

- Artifact: `bartowski/microsoft_Phi-4-mini-instruct-GGUF` at revision
  `7ff82c2aaa4dde30121698a973765f39be5288c0`, `microsoft_Phi-4-mini-instruct-Q4_K_M.gguf`, sha256
  `01999f17c39cc3074afae5e9c539bc82d45f2dd7faa3917c66cbef76fce8c0c2` (checked after download and by the worker).
  GGUF native chat template, 128k trained context.
- How: `diagnostics/worker_phi4mini.py` runs the unmodified gpu-v4 worker from a fresh, manifest-checked
  extraction (`worker/gpu-v4-phi4mini`) and only adds this one model to the in-memory handoff spec and registry.
  Prompts, parser, budgets, context 8192, threads 6, seed 1234, temperature 0, verbosity 4 and the CUDA log
  evidence rule are unchanged. The receipt's `handoff_sha256` is the digest of the extended spec, and
  `phi4-mini.jsonl.phi4mini_note.json` records the addition.
- Bundles: `returns/gpu-v4-phi4mini/`. It has no O-RAN/telecom fine-tune, so it is not part of any paired test.
