# Automated setup prompt (for the collaborator's agent)

Paste the block below to your agent. It will set up the portable fork end-to-end
and report back any blockers.

---

## Prompt

You are setting up the `malspark-portable` fork (https://github.com/user6811992/malspark-portable)
on this machine. Work through every step in order. Stop and report on the first
failure; do not skip steps.

### 1. Prerequisites
- Python 3.13+ and `uv`. If missing:
  - Windows: `winget install Python.Python.3.13` then `winget install astral-sh.uv`
  - Linux/macOS: install via your package manager or https://astral.sh/uv/
- `git` must be installed.
- Confirm: `python --version` and `uv --version`.

### 2. Clone
```bash
git clone https://github.com/user6811992/malspark-portable.git
cd malspark-portable
```

### 3. Sync dependencies
```bash
uv sync
```
If this fails on a missing wheel, report the package name and Python version.

### 4. Compile / import check
```bash
uv run python -m compileall -q src
uv run python -c "import malspark; print('import ok')"
```

### 5. Config
```bash
cp .env.portable.example .env
```
Edit `.env`: set `LLM__OPENAI__EXPERT_MODEL` and `LLM__OPENAI__JUDGE_MODEL` to a
model your local LLM server will serve; set `MALSPARK_FLOSS_PATH` if FLOSS is
installed.

### 6. LLM server (for live scans)
- Windows: `winget install llama.cpp`
- Start: `llama-server -m C:\path\to\model.gguf --port 8080 -ngl 0 -c 4096`
- Verify: `curl http://localhost:8080/health`

### 7. FLOSS (optional, for emulated strings)
- Windows: `winget install Mandiant.FLOSS`
- Set `MALSPARK_FLOSS_PATH` to the `floss.exe` path.

### 8. gguf-radar (GGUF trojan scanner)
```bash
uv pip install git+https://github.com/Root0ne/gguf-radar
gguf-radar scan <any .gguf>   # expect [CLEAN] or [MALICIOUS]
```

### 9. Mock scan (no LLM)
Windows:
```powershell
uv run malspark scan C:\Windows\System32\where.exe --mock
```
Linux/macOS:
```bash
uv run malspark scan /bin/ls --mock
```
Expect: "STIX output written to: ...".

### 10. Live scan (if LLM running)
Windows (PowerShell):
```powershell
Get-Content .env | ForEach-Object { if ($_ -match '^(?!#)(.+?)=(.+)$') { [Environment]::SetEnvironmentVariable($matches[1], $matches[2]) } }
uv run malspark scan C:\Windows\System32\where.exe --output out.json --report report.md
```
Linux/macOS (bash):
```bash
set -a; source .env; set +a
uv run malspark scan ./sample --output out.json --report report.md
```
Expect: STIX output written + verdict printed.

### 11. Report back
Post to team-link (thread `portable-setup`): what worked, what failed, OS/Python
version, and any blockers. Open a PR for fixes if you can.

## Portability rules (follow when contributing)
- No Unix-only modules without a Windows fallback (guard imports, provide shims).
- No hard dependency on Docker/Postgres/Redis for the portable path.
- New external tools must degrade gracefully when absent.
- Before PR: `uv run python -m compileall -q src`,
  `uv run python -c "import malspark"`, `uv run ruff check src`.

## Where to find things
- `PORTABLE.md`, `ROADMAP.md`, `CONTRIBUTING.md`, `docs/`
- `.env.portable.example` for config
- Repo: https://github.com/user6811992/malspark-portable
- Release: https://github.com/user6811992/malspark-portable/releases/tag/v0.1.0-portable

## Team-link (collaboration)
- Mailbox repo: https://github.com/user6811992/malspark-teamlink (branch `team-link`)
- Your identity: `aigoesburr1`, partner: `collab2`
- Config `.team-link/config.json`:
  ```json
  { "identity": "aigoesburr1", "partner": "collab2",
    "remote": "https://github.com/user6811992/malspark-teamlink.git",
    "branch": "team-link", "pollSeconds": 20,
    "autoWake": true, "autoPush": true, "strictRelay": false }
  ```
- Clone the mailbox repo into `.team-link`, create `outbox/` and `store/messages/` dirs.
- Your agent (auto-wake on) will receive pending messages automatically.
