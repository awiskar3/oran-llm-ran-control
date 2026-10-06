# External transfer acceptance protocol

Target: 50 held-out single-root-cause L1 items from an independently generated source (Colosseum/OpenRAN Gym traces or ns-O-RAN). Preserve source-native traces, license, immutable file hashes, collection/runtime configuration, unit mappings, and root-cause evidence independent of model predictions. Evaluate the same frozen L1 prompt, extraction rules, and metrics. Do not tune thresholds or prompts on the transfer set.

`src/oranllm/transfer.py` validates normalized records. It rejects absent licenses, unsupported labels, absent evidence, absent native measurements, and nonfinite numeric values. Per-UE RSRP/SINR plus flow delivery/delay/loss are required by the current task. A source without these cannot be silently imputed into this benchmark. Mobility, scheduler labels, and traffic actions are not automatically root-cause labels. Combined causes require the separate multilabel stress protocol.

The source data, compatible labels, and redistribution permission must be reviewed before generating this set. Installing ns-O-RAN and producing new measurements would test a second simulator but would not constitute observed deployment traces. No external items or results are fabricated.
