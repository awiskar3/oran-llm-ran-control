# Collaborator partial GPU transfer review

Read-only review; original Downloads folder untouched. Preserved copy and SHA256
inventory are recorded in gpu_partial_transfer_20261009.json.

CUDA actually used: positive 16/49 layer offload plus CUDA0 model allocation
2739.88 MiB on GTX 1650 4 GiB. The old literal ggml_cuda guard is a false negative
on the supplied log. The documented wrapper retains a positive offload/allocation
check rather than dropping backend verification entirely; no inference edits in
its inspected code. Cache-RAM=0 and verbosity4 launch overrides are recorded.

17/600 main L1 answers and 2/2 smoke answers validate against frozen gpu-v1 data,
reported artifact/protocol/source hashes and independent reparsing. All 17 main
cases are normal-class prefix cases; no overall accuracy claim is valid. Missing
full receipt is expected for incomplete run. Host source/GGUF bytes are not included
and therefore cannot be independently rehashed from this transfer.

Do not discard or rerun these rows. Resume the same compatible run and return full
raw/receipt/log/configuration evidence. Do not copy partial rows to gpu-v3 or label
GPU offload as full: only 16/49 layers are offloaded. Future L2 needs its complete
release dataset. Importer compatibility fix remains necessary; no main result file
was imported or overwritten. Mac experiments continue unchanged.
