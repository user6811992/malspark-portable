"""Check project structure (expected directories and files).

Usage:
    python scripts/check_structure.py
"""

from __future__ import annotations

from pathlib import Path

EXPECTED = [
    "src/malspark/cli.py",
    "src/malspark/app.py",
    "scripts/batch_scan.py",
    "scripts/gguf_intake_gate.py",
    "scripts/modelscan_intake_gate.py",
    "scripts/hf_provenance.py",
    "scripts/model_diff.py",
    "scripts/sandboxed_preview.py",
    "scripts/gguf_sanitize.py",
    "scripts/web_ui.py",
    "data",
    "docs",
    "tests",
    "README.md",
    "PORTABLE.md",
    "ROADMAP.md",
    "CONTRIBUTING.md",
]


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    ok = True
    for item in EXPECTED:
        target = root / item
        if target.exists():
            print(f"  OK    {item}")
        else:
            print(f"  MISSING {item}")
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
