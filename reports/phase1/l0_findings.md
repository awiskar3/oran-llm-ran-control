# Executed Phase 1 L0 findings

All 19 available local configurations completed the same frozen 450-question subset (150 per difficulty), identical task prompts, eight-token cap and parser. Final native-format outputs are `results/phase1/l0_v4` and `results/phase1/l0_controls_v4`. Artifact, prompt, parser, template and serving identities are recorded in per-model sidecars. Earlier versions remain separately preserved.

The highest observed accuracy is Qwen2.5-7B-ORANSight at 76.44%; its comparison base scores 71.56%. The +4.89 percentage-point paired difference has six-comparison Holm-adjusted p=.0641. This is not evidence of equivalence or a positive primary-family effect at alpha .05.

Three primary comparisons have significant negative differences after Holm adjustment: Tele-Llama-1B (-32.00 points), Tele-Gemma-2B (-16.00), and Phi-3.5-ORANSight (-15.33). The added Tele-Llama-8B pair is exploratory: -0.67 points, p=.851. Discordant counts, credible intervals, stratified bootstrap intervals and MDEs appear in `l0_pairs.csv`.

Qwen3-4B thinking has 100% invalid/length-truncated outputs and zero accuracy under the uniform eight-token budget. Other configurations also show substantial truncation. A truncated output may contain a parseable correct answer, so cutoff and invalid rates are distinct. These findings concern the frozen strict-answer protocol and do not measure unrestricted knowledge or reasoning ability.

Tele interface correction followed upstream documented formats and an independent rendering/token-count probe, not scores. Correction did not improve the 1B L0 result: fallback accuracy 17.11%, native accuracy 15.78%. Published artifact pairs have different training recipes, interfaces and potentially different pretraining parents; they do not isolate a causal fine-tuning intervention.

The 120-item two-human-rater audit is prepared but pending. No human labels were fabricated. Gold-label error rate and audited accuracy remain unavailable.

Canonical subset SHA256: `3e7c19f00860b2824a5129ef5219b4af97182c3bcccc6bae154eb6ac3e765b40`.
