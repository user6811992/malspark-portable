"""Audit dependencies: check for outdated packages and security issues.

Usage:
    python scripts/audit_deps.py
    python scripts/audit_deps.py --json report.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check_outdated() -> list[dict]:
    """Check for outdated packages."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "list", "--outdated", "--format=json"],
            capture_output=True, text=True, timeout=60,
        )
        if result.returncode == 0:
            return json.loads(result.stdout or "[]")
    except Exception:
        pass
    return []


def check_vulnerabilities() -> list[dict]:
    """Check for known vulnerabilities using pip-audit if available."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip_audit", "--format=json"],
            capture_output=True, text=True, timeout=120,
        )
        if result.returncode == 0:
            data = json.loads(result.stdout or "{}")
            return data.get("dependencies", [])
    except FileNotFoundError:
        pass
    except Exception:
        pass
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit dependencies")
    parser.add_argument("--json", type=Path, help="Write JSON report to file")
    args = parser.parse_args()

    print("=== Dependency Audit ===\n")

    outdated = check_outdated()
    print(f"Outdated packages: {len(outdated)}")
    for pkg in outdated[:10]:
        print(f"  {pkg.get('name', '?')}: {pkg.get('version', '?')} -> {pkg.get('latest_version', '?')}")

    vulns = check_vulnerabilities()
    if vulns:
        print(f"\nVulnerabilities found: {len(vulns)}")
        for v in vulns[:10]:
            print(f"  {v.get('name', '?')}: {v.get('vulns', [])}")
    else:
        print("\nNo vulnerabilities found (or pip-audit not installed).")

    report = {"outdated": outdated, "vulnerabilities": vulns}
    if args.json:
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nReport written to {args.json}")

    return 1 if vulns else 0


if __name__ == "__main__":
    sys.exit(main())
