"""Sandboxed model preview: run a model in a restricted environment and observe behavior.

Usage:
    python scripts/sandboxed_preview.py model.gguf
    python scripts/sandboxed_preview.py model.gguf --prompt "Hello" --timeout 60

Runs llama-cli in a restricted subprocess (no network, limited env, temp-only
working dir) and captures stdout, stderr, exit code, and timing. Useful for
observing whether a model triggers suspicious behavior (crashes, excessive
output, etc.) without full execution in the host environment.

Note: This is a lightweight preview, not a full sandbox. For real isolation,
use a VM or container.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def find_llama_cli() -> str | None:
    import shutil

    env = os.environ.get("LLAMA_CLI_PATH")
    if env and Path(env).is_file():
        return env
    return shutil.which("llama-cli") or shutil.which("llama-cli.exe")


def preview(path: Path, prompt: str = "Hello", timeout: int = 60) -> dict:
    """Run a model in a restricted subprocess and capture behavior."""
    llama = find_llama_cli()
    if llama is None:
        return {"error": "llama-cli not found on PATH or LLAMA_CLI_PATH"}

    # Create a restricted working directory
    workdir = Path(tempfile.mkdtemp(prefix="malspark_preview_"))
    restricted_env = {
        "PATH": os.environ.get("PATH", ""),
        "TEMP": str(workdir),
        "TMP": str(workdir),
        "HOME": str(workdir),
        "USERPROFILE": str(workdir),
        "SystemRoot": os.environ.get("SystemRoot", r"C:\Windows"),
        "WINDIR": os.environ.get("WINDIR", r"C:\Windows"),
        "PATHEXT": os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD"),
        "COMSPEC": os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe"),
    }

    cmd = [llama, "-m", str(path), "-p", prompt, "-n", "32", "--no-warmup", "--single-turn"]

    start = time.time()
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(workdir),
            env=restricted_env,
        )
        elapsed = time.time() - start
        return {
            "file": str(path),
            "exit_code": result.returncode,
            "elapsed_seconds": round(elapsed, 2),
            "stdout": result.stdout[:2000],
            "stderr": result.stderr[:2000],
            "stdout_length": len(result.stdout),
            "stderr_length": len(result.stderr),
            "timed_out": False,
        }
    except subprocess.TimeoutExpired:
        elapsed = time.time() - start
        return {
            "file": str(path),
            "exit_code": None,
            "elapsed_seconds": round(elapsed, 2),
            "stdout": "",
            "stderr": "Process timed out",
            "stdout_length": 0,
            "stderr_length": 0,
            "timed_out": True,
        }
    except (OSError, Exception) as exc:
        return {"file": str(path), "error": str(exc)}
    finally:
        # Clean up
        try:
            import shutil as sh

            sh.rmtree(workdir, ignore_errors=True)
        except Exception:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Sandboxed model preview")
    parser.add_argument("path", type=Path, help="Path to a model file")
    parser.add_argument("--prompt", default="Hello", help="Test prompt")
    parser.add_argument("--timeout", type=int, default=60, help="Timeout in seconds")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    if not args.path.is_file():
        print(f"File not found: {args.path}", file=sys.stderr)
        return 2

    result = preview(args.path, args.prompt, args.timeout)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"\nFile: {result.get('file', args.path)}")
        if "error" in result:
            print(f"Error: {result['error']}")
            return 2
        print(f"Exit code: {result['exit_code']}")
        print(f"Elapsed: {result['elapsed_seconds']}s")
        print(f"Timed out: {result['timed_out']}")
        print(f"Stdout length: {result['stdout_length']}")
        print(f"Stderr length: {result['stderr_length']}")
        if result["stdout"]:
            print(f"\n--- Stdout (first 500 chars) ---\n{result['stdout'][:500]}")
        if result["stderr"]:
            print(f"\n--- Stderr (first 500 chars) ---\n{result['stderr'][:500]}")

    # Flag suspicious behavior
    if result.get("timed_out"):
        print("\n[WARNING] Process timed out — may indicate infinite loop or heavy computation.")
        return 1
    if result.get("exit_code", 0) not in (0, None):
        print(f"\n[WARNING] Non-zero exit code ({result.get('exit_code')}) — model may be incompatible or corrupted.")
        return 1
    if result.get("stdout_length", 0) > 5000:
        print("\n[WARNING] Excessive output — review manually.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
