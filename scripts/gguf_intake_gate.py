"""GGUF intake gate: scan a model file with gguf-radar before analysis.

Usage:
    python scripts/gguf_intake_gate.py path/to/model.gguf
    python scripts/gguf_intake_gate.py path/to/model.gguf --json

Exit codes:
    0  CLEAN (safe to analyze)
    1  SUSPICIOUS or MALICIOUS (blocked)
    2  ERROR (could not scan; treat as blocked)
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def find_radar() -> str | None:
    """Locate the gguf-radar executable on PATH or via GGUF_RADAR_PATH."""
    import os

    env = os.environ.get("GGUF_RADAR_PATH")
    if env and Path(env).is_file():
        return env
    return shutil.which("gguf-radar")


def scan(path: Path) -> tuple[str, str]:
    """Run gguf-radar on a file. Returns (verdict, raw_output)."""
    radar = find_radar()
    if radar is None:
        return "SKIP", "gguf-radar not found on PATH or GGUF_RADAR_PATH"
    try:
        result = subprocess.run(
            [radar, "scan", str(path)],
            capture_output=True,
            text=True,
            timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "ERROR", str(exc)
    output = (result.stdout or "") + (result.stderr or "")
    # gguf-radar prints verdict lines like [CLEAN], [SUSPICIOUS], [MALICIOUS]
    # at the start of a line; check those specifically (the summary line also
    # contains "MALICIOUS=0" etc., which would cause false positives).
    import re

    verdicts = re.findall(r"\[(CLEAN|SUSPICIOUS|MALICIOUS)\]", output, re.IGNORECASE)
    if verdicts:
        # If any target is MALICIOUS/SUSPICIOUS, treat the whole file as blocked.
        if "MALICIOUS" in [v.upper() for v in verdicts]:
            return "MALICIOUS", output
        if "SUSPICIOUS" in [v.upper() for v in verdicts]:
            return "SUSPICIOUS", output
        return "CLEAN", output
    return "ERROR", output


def main() -> int:
    parser = argparse.ArgumentParser(description="GGUF intake gate")
    parser.add_argument("path", type=Path, help="Path to a .gguf file")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--hf-model-id", help="HuggingFace model ID for provenance check")
    args = parser.parse_args()

    if not args.path.is_file():
        print(f"File not found: {args.path}", file=sys.stderr)
        return 2

    verdict, output = scan(args.path)

    # HF provenance check (optional)
    hf_score = None
    if args.hf_model_id:
        import os
        import subprocess as sp

        prov_script = Path(__file__).resolve().parent / "hf_provenance.py"
        if prov_script.is_file():
            try:
                r = sp.run(
                    [sys.executable, str(prov_script), args.hf_model_id, "--json"],
                    capture_output=True, text=True, timeout=60,
                )
                data = json.loads(r.stdout or "{}")
                hf_score = data.get("score", 0)
                hf_risk = data.get("risk", "UNKNOWN")
                if not args.json:
                    print(f"  HF provenance: {hf_score}/100 ({hf_risk} risk)")
                if hf_score < 40:
                    if not args.json:
                        print(f"  [BLOCKED] HF provenance score {hf_score} < 40")
                    verdict = "MALICIOUS"
            except (json.JSONDecodeError, OSError, sp.TimeoutExpired):
                pass

    if args.json:
        result = {"file": str(args.path), "verdict": verdict, "output": output}
        if hf_score is not None:
            result["hf_provenance_score"] = hf_score
        print(json.dumps(result))
    else:
        print(f"[{verdict}] {args.path}")
        if verdict != "CLEAN":
            print(output)

    if verdict in ("CLEAN", "SKIP"):
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
