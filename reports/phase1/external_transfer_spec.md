# External transfer acceptance protocol

Target: 50 held-out single-root-cause L1 items from an independently generated source (Colosseum/OpenRAN Gym traces or ns-O-RAN). Preserve source-native traces, license, immutable file hashes, collection/runtime configuration, unit mappings, and root-cause evidence independent of model predictions. Evaluate the same frozen L1 prompt, extraction rules, and metrics. Do not tune thresholds or prompts on the transfer set.

`src/oranllm/transfer.py` validates normalized records. It rejects absent licenses, unsupported labels, absent evidence, absent native measurements, and nonfinite numeric values. Per-UE RSRP/SINR plus flow delivery/delay/loss are required by the current task. A source without these cannot be silently imputed into this benchmark. Mobility, scheduler labels, and traffic actions are not automatically root-cause labels. Combined causes require the separate multilabel stress protocol.

The source data, compatible labels, and redistribution permission must be reviewed before generating this set. Installing ns-O-RAN and producing new measurements would test a second simulator but would not constitute observed deployment traces. No external items or results are fabricated.

The read-only probe on 2026-10-06 fetched the [source repository](https://github.com/wineslab/open-ran-commercial-traffic-twinning-dataset) README, commit and CC-BY-SA-4.0 license successfully. Its listed experiments vary traffic cluster, slice PRB allocation and scheduler; they do not supply reviewed labels for this benchmark's five root causes. The Northeastern trace collection could not be fetched: the browser received HTTP 403 and the direct HTTP probe received a closed connection. Exact responses and source files are under `reports/phase1/external_source`. No claim is made that the public source is permanently unavailable; this execution could not access the trace files or establish compatible labels.

The alternative [ns-O-RAN module](https://github.com/o-ran-sc/sim-ns3-o-ran-e2)
is public GPL-2.0 software. Its [official setup tutorial](https://openrangym.com/tutorials/ns-o-ran)
uses a Docker-hosted near-RT RIC, a separate e2sim library, and an SCTP connection,
with Ubuntu development dependencies. This Mac has no `docker`, `podman`,
`e2sim`, or `qemu-system-aarch64` executable. No working Linux/SCTP/near-RT-RIC
environment or previously collected compatible ns-O-RAN traces were supplied.
The source is accessible; the documented execution stack is unavailable here.
An unvalidated replacement for that stack would not establish external validity.

The reviewer can unblock transfer by providing either licensed source-native
trace records with defensible root-cause evidence and the required measurements,
or a working ns-O-RAN execution environment plus a preregistered fault-injection
and independent measurement-validation protocol. Then adapt 50 held-out records,
validate units and missingness, freeze hashes, and evaluate all configurations
without changing the primary prompts or visibility thresholds. Report the
external test separately and distinguish independent simulation from field data.

A read-only retry on 2026-10-07 at 05:05 UTC, after the network-availability update, reached the same Northeastern collection but returned HTTP 403 (10-byte response). The exact response and SHA256 are retained in `external_source/northeastern_retry_20261007.json` and its `.body` file. Network connectivity therefore does not resolve trace access or the independent root-cause-label requirement. Local simulation and model work continues independently.
