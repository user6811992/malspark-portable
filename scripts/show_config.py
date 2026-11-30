"""Show the current Malspark configuration from .env or environment.

Usage:
    python scripts/show_config.py
    python scripts/show_config.py --env-file .env.portable.example
"""

from __future__ import annotations

import argparse
from pathlib import Path


def parse_env(path: Path) -> dict[str, str]:
    result = {}
    if not path.is_file():
        return result
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, _, value = line.partition("=")
            result[key.strip()] = value.strip()
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Show Malspark configuration")
    parser.add_argument("--env-file", type=Path, help="Path to .env file")
    args = parser.parse_args()

    env_file = args.env_file or Path(".env")
    if env_file.is_file():
        print(f"Config from {env_file}:")
        config = parse_env(env_file)
        for key, val in sorted(config.items()):
            display = "***" if "KEY" in key or "SECRET" in key or "TOKEN" in key else val
            print(f"  {key} = {display}")
    else:
        print(f"No .env file found at {env_file}")
        print("Using environment variables only.")

    # Also show .env.portable.example if it exists
    example = Path(".env.portable.example")
    if example.is_file() and not args.env_file:
        print(f"\nTemplate available: {example}")
        print("Copy to .env and edit: cp .env.portable.example .env")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
