"""Check that all required and optional tools are available.

Usage:
    python scripts/check_all_tools.py
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path


TOOLS = [
    ("gguf-radar", "GGUF_RADAR_PATH", "gguf-radar", False),
    ("modelscan", "MODELSCAN_PATH", "modelscan", False),
    ("floss", "MALSPARK_FLOSS_PATH", "floss", False),
    ("llama-cli", "LLAMA_CLI_PATH", "llama-cli", False),
    ("llama-server", None, "llama-server", False),
    ("ruff", None, "ruff", False),
    ("git", None, "git", True),
    ("python", None, "python", True),
]


def main() -> int:
    print("Tool availability:")
    missing_required = 0
    for name, env_var, binary, required in TOOLS:
        path = None
        if env_var:
            env = os.environ.get(env_var)
            if env and Path(env).is_file():
                path = env
        if path is None:
            path = shutil.which(binary)
        status = "OK" if path else ("MISSING (required)" if required else "MISSING (optional)")
        if not path and required:
            missing_required += 1
        print(f"  {name:16s} {status}")
        if path:
            print(f"    -> {path}")

    if missing_required:
        print(f"\n{missing_required} required tool(s) missing.")
        return 1
    print("\nAll required tools available.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
