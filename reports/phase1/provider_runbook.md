# Unavailable provider runs

The presence-only credential inventory is in `provider_access.json`; no credential values are stored. Current local execution has no authenticated OpenAI, Anthropic, Google or remote inference endpoint. Provider adapters have fixture coverage, but fixture responses are never benchmark results.

`configs/phase1_providers.example.yaml` specifies six separate vendor/tier rows. The reviewer must choose exact accessible model versions and verify each endpoint's decoding and output-limit support before executing. Placeholder IDs intentionally fail validation. Record the provider's official version documentation and access date with the configured IDs; no stale flagship alias has been selected automatically.

```sh
.venv/bin/python scripts/phase1_evaluate.py --level 1 \
  --data data/phase1/l1_v2.jsonl \
  --provider-config configs/phase1_providers.local.yaml \
  --models api-openai-flagship \
  --out-dir results/phase1/l1_api_repeat1
```

Use the corresponding final dataset for each level. Repeat the identical configuration in three separate directories (`repeat1`, `repeat2`, `repeat3`) when the endpoint cannot honor a seed. Do not mix these responses into a local model's row. Apply the same user prompt, parser and output budget at each level, record any unsupported decoding setting explicitly, and report the mean and range across repeats. Repeating requires actual authenticated requests; no synthetic repeat is valid.

L2 runs additionally require the corrected simulator environment and `--simulate`. The same pinned simulator executable must score all models. API wall-clock latency excludes network simulation and is not hardware-comparable; observed task latency must include the complete scoring path. Costs require measured billed usage and verified prices at the access date, including cached-input and reasoning-token distinctions where relevant. Unknown costs remain null.

For a remote open-weight frontier, use a separately pinned artifact/server configuration and endpoint. The local 16 GB host cannot provide the intended large-frontier tier. No authenticated remote endpoint is presently configured; this remains an external dependency.

Provider-specific sidecars now record managed/unknown context limits, no applied seed, adapter/evaluator/parser source hashes and actual provider configuration. They do not label an API as local llama.cpp/Metal hardware. Configured and returned model IDs are separate; a missing returned ID remains null, and unexpected returned IDs fail unless an explicit `allowed_response_model_ids` list permits them.

After three genuinely executed identified runs, use `scripts/phase1_provider_repeats.py --level LEVEL --data DATA --results REPEAT1 REPEAT2 REPEAT3 --out REPORT.json`. It validates identical identities/datasets, complete answers, no unresolved transport/simulation failures, and distinct saved run files. It reports mean/range across three runs rather than treating them as three times as many independent items. API latency stays separate; cost is null until actual usage and sourced pricing establish it.
