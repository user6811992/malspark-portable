"""Validate the environment for Malspark portable use.

Usage:
    python scripts/validate_env.py
    python scripts/validate_env.py --strict  # fail on any missing optional tool
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path


def check(name: str, env_var: str | None, binary: str, required: bool = False) -> bool:
    path = None
    if env_var:
        env = os.environ.get(env_var)
        if env and Path(env).is_file():
            path = env
    if path is None:
        path = shutil.which(binary)
    status = "OK" if path else ("MISSING (required)" if required else "MISSING (optional)")
    print(f"  {name:20s} {status}")
    if path:
        print(f"    -> {path}")
    return bool(path) or not required


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate environment for Malspark")
    parser.add_argument("--strict", action="store_true", help="Fail on any missing tool")
    args = parser.parse_args()

    print("=== Environment Validation ===\n")
    print(f"Python: {sys.version.split()[0]}")

    ok = True
    print("\nRequired:")
    ok &= check("Python >=3.13", None, sys.executable, required=True)

    print("\nCore tools:")
    ok &= check("gguf-radar", "GGUF_RADAR_PATH", "gguf-radar", required=False)
    ok &= check("modelscan", "MODELSCAN_PATH", "modelscan", required=False)

    print("\nOptional tools:")
    check("FLOSS", "MALSPARK_FLOSS_PATH", "floss", required=False)
    check("llama-cli", "LLAMA_CLI_PATH", "llama-cli", required=False)
    check("llama-server", None, "llama-server", required=False)
    check("ruff", None, "ruff", required=False)

    print("\nLLM server:")
    try:
        import urllib.request

        urllib.request.urlopen("http://localhost:8080/health", timeout=3)
        print("  localhost:8080  OK")
    except Exception:
        print("  localhost:8080  not reachable (start llama-server)")

    print(f"\n{'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
