# Setup (portable)

See [PORTABLE.md](../PORTABLE.md) for the no-Docker quick start.

## Prerequisites
- Python 3.13+ and uv
- llama.cpp (local OpenAI-compatible server)
- Optional: FLOSS (emulated strings), gguf-radar (GGUF trojan detection)

## Environment
Copy `.env.portable.example` to `.env` and edit paths. Key variables:
- `LLM__PROVIDER`, `LLM__OPENAI__BASE_URL`, `LLM__OPENAI__API_KEY`, `LLM__OPENAI__EXPERT_MODEL`, `LLM__OPENAI__JUDGE_MODEL`
- `SANDBOX__PROVIDER` (mock for portable)
- `STATIC__PROVIDER` (ghidra default, degrades without server; `none` to disable)
- `MALSPARK_FLOSS_PATH`
