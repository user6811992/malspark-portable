"""GGUF sanitize: build a clean copy of a GGUF file with same weights.

Wraps gguf-radar sanitize to strip/replace poisoned chat templates and
duplicate metadata keys. Optionally verifies the result with a fresh scan.

Usage:
    python scripts/gguf_sanitize.py path/to/model.gguf -o clean.gguf
    python scripts/gguf_sanitize.py path/to/model.gguf -o clean.gguf --strip-template
    python scripts/gguf_sanitize.py path/to/model.gguf -o clean.gguf --replace-template template.jinja
    python scripts/gguf_sanitize.py path/to/model.gguf -o clean.gguf --verify
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def find_radar() -> str | None:
    import os

    env = os.environ.get("GGUF_RADAR_PATH")
    if env and Path(env).is_file():
        return env
    return shutil.which("gguf-radar")


def sanitize(
    path: Path,
    output: Path,
    strip_template: bool = False,
    replace_template: Path | None = None,
    keep_last_duplicate: bool = False,
    json_output: bool = False,
) -> tuple[int, str]:
    """Run gguf-radar sanitize. Returns (exit_code, output)."""
    radar = find_radar()
    if radar is None:
        return 2, "gguf-radar not found on PATH or GGUF_RADAR_PATH"

    cmd = [radar, "sanitize", str(path), "-o", str(output)]
    if strip_template:
        cmd.append("--strip-template")
    if replace_template is not None:
        cmd += ["--replace-template", str(replace_template)]
    if keep_last_duplicate:
        cmd.append("--keep-last-duplicate")
    if json_output:
        cmd += ["--json", "-"]

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=600,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 2, str(exc)

    output = (result.stdout or "") + (result.stderr or "")
    return result.returncode, output.strip()


def verify_clean(path: Path) -> tuple[str, str]:
    """Re-scan a file with gguf-radar. Returns (verdict, output)."""
    radar = find_radar()
    if radar is None:
        return "SKIP", "gguf-radar not found"
    try:
        result = subprocess.run(
            [radar, "scan", str(path)],
            capture_output=True, text=True, timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "ERROR", str(exc)
    output = (result.stdout or "") + (result.stderr or "")
    import re

    verdicts = re.findall(r"\[(CLEAN|SUSPICIOUS|MALICIOUS)\]", output, re.IGNORECASE)
    if "MALICIOUS" in [v.upper() for v in verdicts]:
        return "MALICIOUS", output.strip()
    if "SUSPICIOUS" in [v.upper() for v in verdicts]:
        return "SUSPICIOUS", output.strip()
    if "CLEAN" in [v.upper() for v in verdicts]:
        return "CLEAN", output.strip()
    return "ERROR", output.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Sanitize a GGUF model file")
    parser.add_argument("path", type=Path, help="Path to input GGUF file")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output path for clean copy")
    parser.add_argument("--strip-template", action="store_true", help="Remove chat template")
    parser.add_argument("--replace-template", type=Path, help="Replace chat template with .jinja file")
    parser.add_argument("--keep-last-duplicate", action="store_true", help="Keep last duplicate metadata key")
    parser.add_argument("--verify", action="store_true", help="Re-scan output after sanitizing")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args()

    if not args.path.is_file():
        print(f"File not found: {args.path}", file=sys.stderr)
        return 2

    if args.output.resolve() == args.path.resolve():
        print("Output must differ from input.", file=sys.stderr)
        return 2

    print(f"Sanitizing: {args.path}")
    code, output = sanitize(
        args.path,
        args.output,
        strip_template=args.strip_template,
        replace_template=args.replace_template,
        keep_last_duplicate=args.keep_last_duplicate,
        json_output=args.json,
    )
    print(output)

    if code != 0:
        print(f"\nSanitize failed (exit {code}).", file=sys.stderr)
        return code

    if not args.output.is_file():
        print("Output file not created.", file=sys.stderr)
        return 2

    print(f"\nClean copy written to: {args.output}")

    if args.verify:
        print("\nVerifying clean copy...")
        verdict, vout = verify_clean(args.output)
        print(f"Verdict: {verdict}")
        if verdict in ("SUSPICIOUS", "MALICIOUS"):
            print("[WARNING] Sanitized file still flagged. Review manually.", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
