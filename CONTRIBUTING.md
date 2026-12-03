# Contributing to the portable fork

## Dev setup
```bash
git clone https://github.com/user6811992/malspark-portable.git
cd malspark-portable
uv sync
cp .env.portable.example .env
```

## Branching
Branch from `main`, open PRs against `main`. The daily upstream-sync automation
merges new Malspark features; resolve conflicts keeping both upstream features
and our portability fixes.

## Portability rules
- No Unix-only modules without a Windows fallback (guard imports).
- No hard dependency on Docker/Postgres/Redis for the portable path.
- New external tools must degrade gracefully when absent.
- Run `uv run python -m compileall -q src` and `uv run python -c "import malspark"`
  before submitting.

## Windows test runs and antivirus

The suite writes small synthetic PE files to its temporary directories. A
host whose antivirus quarantines them skips those modules (the conftest probe
detects it). To run them, exclude a dedicated directory in the antivirus
product and point the test run's temp variables at it:

```powershell
New-Item -ItemType Directory -Force D:\malspark-av-tmp
$env:TEMP = 'D:\malspark-av-tmp'
$env:TMP  = 'D:\malspark-av-tmp'
uv run pytest tests/ -q
```

## Code style
Ruff (line length 100, target py313). Run `uv run ruff check src`.

## Testing after every change
Both setups (maintainer and contributor) must run and report results after each
change or progression:

1. `uv run python -m compileall -q src`
2. `uv run python -c "import malspark"`
3. `uv run malspark scan <file> --mock` (STIX output written)
4. If an LLM server is running: one live scan with `--output out.json --report report.md`

Report pass/fail and any errors to the `collab-checkin` team-link thread.
Do not merge a change that breaks either setup.
