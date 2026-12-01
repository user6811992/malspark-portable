"""Check all tools are available (alias for check_all_tools).

Usage:
    python scripts/check_all_tools_available.py
"""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_all_tools import main

if __name__ == "__main__":
    raise SystemExit(main())
