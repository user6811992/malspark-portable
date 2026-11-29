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

## Code style
Ruff (line length 100, target py313). Run `uv run ruff check src`.
