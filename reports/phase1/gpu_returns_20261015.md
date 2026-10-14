# Collaborator GPU returns imported on 2026-10-15

Four completed `gpu-v4-tele-verb3` bundles from
`phase1-gpu-results-adhyadesh` commit `baa2cc4a` were validated and imported.
The bundle archive SHA256 values and each archive's internal file manifest
were checked before extraction. The embedded `gpu-v4` handoff manifest matched
the frozen local release. Each answer file, sidecar, receipt, hardware profile,
server log, runtime command, and GPU evidence was then validated by
`scripts/phase1_gpu_import.py`. Original inference outputs, logs, runtime
records, GPU samples, wrapper source, and source-commit/bundle hashes are
preserved under `results/phase1/gpu_imports/gpu-v4/`.

| Model | Level | Complete cases | Parse-valid | Result |
|---|---:|---:|---:|---:|
| `tele-llama3-8b` | L1 | 600/600 | 592 | 19.33% accuracy; 96.67% of outputs chose the same label |
| `tele-llama3-8b` | L2 | 240/240 | 151 | 12.50% success; mean gain 0.1537; 89 invalid proposals |
| `gemma2-2b-tele` | L2 | 240/240 | 240 | 30.00% success; mean gain 0.5124 |
| `llama3.2-1b-tele` | L2 | 240/240 | 0 | 0% success; every proposal failed parsing |

All three L2 runs were scored with the pinned Phase 1 ns-3 simulator and have
zero `sim_error` rows. Invalid proposals remain failures in the denominator.
The L1 Tele-Llama result is below the 20% balanced-class chance reference and
shows a strong output-label collapse; this negative result is retained as
observed. The model's paired difference from its corresponding Llama 3-8B
control is reported in `reports/phase1/l1_pairs.csv` and `l2_pairs.csv`; the
L2 confidence interval spans zero, which is not evidence of equivalence.

## Tele serving exception

The frozen Tele chat template fails llama.cpp's startup probe rendering at log
verbosity 4. The collaborator therefore used verbosity 3, leaving the real
one-user prompts, template, decoding, parser, NGL, context, and thread settings
unchanged. Since verbosity 3 suppresses the normal CUDA offload log lines, the
returns use `nvidia-smi` process-VRAM samples collected every two seconds. The
importer checks each sample file hash and validates positive VRAM, sample
count, PID, GPU UUID, and exact full command line against each recorded server
launch. It also checks the receipt's exception against the hardware profile
and the preserved `worker_televerb3.py` note. The evidence rule is
`nvidia-smi-process-vram-v1`; these Tele returns are clearly identified as
using that documented serving exception.

The same collaborator branch includes full `phi4-mini` L1/L2 bundles. They are
not imported into the primary benchmark because `phi4-mini` is absent from the
frozen `gpu-v4` assignment manifest. Incorporating it requires a separately
versioned assignment/protocol decision; the source bundles remain available
on the collaborator branch. The incomplete/partial Tele bundles were not used.
