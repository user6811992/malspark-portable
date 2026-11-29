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
```
Detects chat-template poisoning and bytes appended after the last tensor.
