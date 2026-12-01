"""Check that required environment variables are set.

Usage:
    python scripts/check_env_vars.py
    python scripts/check_env_vars.py --required GGUF_RADAR_PATH MODELSCAN_PATH
"""

from __future__ import annotations

import argparse
import os


def main() -> int:
    parser = argparse.ArgumentParser(description="Check environment variables")
    parser.add_argument("--required", nargs="*", default=[], help="Required env vars")
    parser.add_argument("--recommended", nargs="*", default=["GGUF_RADAR_PATH", "MODELSCAN_PATH", "MALSPARK_FLOSS_PATH"], help="Recommended env vars")
    args = parser.parse_args()

    missing_required = []
    missing_recommended = []

    for var in args.required:
        if not os.environ.get(var):
            missing_required.append(var)
            print(f"  MISSING (required): {var}")
        else:
            print(f"  OK: {var}")

    for var in args.recommended:
        if var in args.required:
            continue
        if not os.environ.get(var):
            missing_recommended.append(var)
            print(f"  MISSING (optional): {var}")
        else:
            print(f"  OK: {var}")

    if missing_required:
        print(f"\nMissing required: {', '.join(missing_required)}")
        return 1
    if missing_recommended:
        print(f"\nMissing optional: {', '.join(missing_recommended)}")
        print("Set them or run: python scripts/validate_env.py --fix")
    else:
        print("\nAll environment variables set.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
