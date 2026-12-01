"""Report environment info for debugging.

Usage:
    python scripts/report_env.py
    python scripts/report_env.py --json
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Report environment info")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    info = {
        "python_version": sys.version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python_executable": sys.executable,
        "cwd": str(Path.cwd()),
        "env_vars": {k: v for k, v in os.environ.items() if k.startswith(("MALSPARK_", "LLM__", "SANDBOX__", "STATIC__", "GGUF_", "HF_"))},
    }

    if args.json:
        print(json.dumps(info, indent=2))
    else:
        print(f"Python: {info['python_version'].split()[0]}")
        print(f"Platform: {info['platform']}")
        print(f"Machine: {info['machine']}")
        print(f"Executable: {info['python_executable']}")
        print(f"CWD: {info['cwd']}")
        print(f"\nMalspark env vars: {len(info['env_vars'])}")
        for k, v in sorted(info["env_vars"].items()):
            display = "***" if "KEY" in k or "TOKEN" in k or "SECRET" in k else v
            print(f"  {k} = {display}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
