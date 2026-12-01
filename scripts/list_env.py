"""List all environment variables relevant to Malspark.

Usage:
    python scripts/list_env.py
    python scripts/list_env.py --all
"""

from __future__ import annotations

import argparse
import os


MALSPARK_VARS = [
    "LLM__PROVIDER", "LLM__MODEL", "LLM__API_KEY", "LLM__BASE_URL",
    "SANDBOX__PROVIDER", "STATIC__PROVIDER",
    "GGUF_RADAR_PATH", "MODELSCAN_PATH", "MALSPARK_FLOSS_PATH",
    "LLAMA_CLI_PATH", "LLAMA_SERVER_PATH",
    "HF_TOKEN", "HF_HOME",
    "MALSPARK_DATA_DIR", "MALSPARK_SCRIPTS_DIR",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="List Malspark environment variables")
    parser.add_argument("--all", action="store_true", help="Show all env vars")
    args = parser.parse_args()

    if args.all:
        for key in sorted(os.environ):
            print(f"{key}={os.environ[key]}")
        return 0

    print("Malspark environment variables:")
    for var in MALSPARK_VARS:
        val = os.environ.get(var, "(not set)")
        if "KEY" in var or "TOKEN" in var or "SECRET" in var:
            val = "***" if val != "(not set)" else val
        print(f"  {var:28s} = {val}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
