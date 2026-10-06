# Tele instruction-format correction

The core Llama-3.2-1B-Tele and Gemma-2-2B-Tele GGUF artifacts lack a native
`tokenizer.chat_template`. Runtime inspection of llama.cpp build
`b11146-7fe450e19` showed a ChatML fallback with user/assistant delimiters.
The exact properties, rendered prompts and independent diagnostic replies
are preserved in `template_probe.json`.

The upstream [Gemma model card](https://huggingface.co/AliMaatouk/Gemma-2-2B-Tele-it)
and [8B Llama model card](https://huggingface.co/AliMaatouk/LLama-3-8B-Tele-it)
describe plain instructions followed by a newline and direct tokenization.
The same interface is documented for
[Llama-3.2-1B-Tele](https://huggingface.co/AliMaatouk/Llama-3.2-1B-Tele-it).
The downloaded 8B Tele GGUF also lacks a native chat template.

Pinned upstream card revisions and content hashes are recorded in
`external_source/tele_interface_sources.json`, with the exact local cards.
These document the interface; they are not claims about the revision from
which the pre-existing quantized weights were converted.

`configs/phase1_instruction_newline.jinja` restores that documented interface
for all three Tele artifacts. Every other model retains its artifact's native
template. This uniform policy uses documented model interfaces with identical
user task text, parser, decoding seed/temperature and output cap at each
level. It does not select formats by benchmark score or change scoring rules.
Architecture/native-format differences remain part of the published artifact
comparison; they do not establish a pure causal fine-tuning effect.

The corrected independent probe in `template_probe_corrected.json` validates
each actual rendered prompt and checks that the chat endpoint and documented
raw-completion interface evaluate equal token counts. `/apply-template` may
omit BOS because tokenizer special-token handling occurs at the endpoint;
the count check verifies consistent handling. The initial overly strict
diagnostic BOS-string assertion failed; that failed log remains preserved.
No diagnostic response is a benchmark score or a human annotation.

Earlier L0 outputs remain in `l0_v2`, `l0_v3` and `l0_controls`. Final reruns
use `l0_v4` and `l0_controls_v4`. Their identities bind the exact template
file contents and parser source hashes. No prior answer is copied into the
new experiments. A native-format correction may improve, worsen or leave
scores unchanged; all results will be reported as observed.

## Executed paired L0 diagnostic

On the same frozen items/weights/task text/cap/parser/server, native formatting changed Tele-Llama-1B accuracy from 17.11% to 15.78%, Tele-Gemma-2B from 5.33% to 42.00%, and Tele-Llama-8B from 51.33% to 64.89%. Thus the interface defect materially affected two artifacts but does not explain every weak domain result. `l0_template_effect.md` supplies aligned discordant counts, paired credible/bootstrap intervals and a separate three-contrast Holm family. This diagnostic is not pooled into the six primary domain comparisons. Host runtime load differed, so its latency is not a causal serving-efficiency contrast.
