# Portable (no-Docker) quick start

This fork runs Malspark on a single machine without Docker, Postgres, Redis or MinIO.
Tested on Windows 11 + Python 3.13; should work on Linux/macOS with the same steps.

## 1. Install prerequisites

- Python 3.13+ and `uv` (https://astral.sh/uv/)
- llama.cpp (Windows: `winget install llama.cpp`) for the local LLM
- Optional: FLOSS (`winget install Mandiant.FLOSS`) for emulated strings
- Optional: gguf-radar (`uv pip install git+https://github.com/Root0ne/gguf-radar`) for GGUF trojan detection

## 2. Set up the environment

```bash
git clone https://github.com/user6811992/malspark-portable.git
cd malspark-portable
uv sync
cp .env.portable.example .env   # edit paths
```

## 3. Start a local LLM (OpenAI-compatible)

```bash
llama-server -m /path/to/model.gguf --port 8080 -ngl 0 -c 4096
```

## 4. Scan a file

```bash
# mock mode (no LLM, uses fixtures)
uv run malspark scan ./sample.exe --mock

# live mode (uses the local LLM)
set -a; source .env; set +a
uv run malspark scan ./sample.exe --output out.json --report report.md
```

## 5. Check a GGUF for trojans before scanning

```bash
gguf-radar scan ./model.gguf
```

## Notes

- Sandbox defaults to `mock` (no detonation). For real dynamic analysis, point
  `SANDBOX__PROVIDER` at a CAPE/Triage/rest backend.
- Static analysis defaults to `ghidra`, which degrades gracefully when no Ghidra
  MCP server is running. Set `STATIC__PROVIDER=none` to disable it entirely.
- For cloud LLMs, set `LLM__PROVIDER=openai` with a real base URL and API key
  (or `anthropic`/`google`).
