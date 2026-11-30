# Scanning

## Per-file scan
```bash
uv run malspark scan ./sample.exe --output out.json --report report.md
```
The sample is hashed automatically; no pre-staging needed.

## Mock mode
```bash
uv run malspark scan ./sample.exe --mock
```
Runs the full pipeline with fixture data (no LLM, no tools).

## GGUF trojan check (before analysis)
```bash
gguf-radar scan ./model.gguf
# or use the intake gate wrapper:
python scripts/gguf_intake_gate.py ./model.gguf   # exit 0=CLEAN, 1=blocked, 2=error
```
Detects chat-template poisoning and bytes appended after the last tensor.

**False positives:** multimodal models (e.g., LFM3-Omni) may trigger
`conditional_logic_bomb` because their chat templates contain legitimate
content-type conditionals (e.g., `content.get("type") == "audio_out"`).
Always extract and read the template before treating a SUSPICIOUS verdict as
malicious. Use `gguf-dump` or the helper in `scripts/`.

## Other model formats
For non-GGUF models (pickle, PyTorch, etc.), use ProtectAI's `modelscan`:
```bash
pip install modelscan
modelscan -p ./model.pkl
```
For backdoor/data-poisoning detection in pretrained weights, see oss-slu/mithridatium
(research-grade, requires PyTorch).
