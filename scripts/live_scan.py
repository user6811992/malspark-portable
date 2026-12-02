"""Live LLM scan: start llama-server and run a real scan (no --mock).

Usage:
    python scripts/live_scan.py --model path/to/model.gguf
    python scripts/live_scan.py --model path/to/model.gguf --port 8080
    MALSPARK_LIVE_MODEL=path/to/model.gguf python scripts/live_scan.py

Paths are discovered from the repository, PATH, and environment variables:
``LLAMA_SERVER``, ``MALSPARK_BIN``, ``MALSPARK_PYTHON``, ``GGUF_RADAR_PATH``,
and ``MALSPARK_LIVE_MODEL``. No user-specific absolute paths are required.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _first_file(*paths: Path) -> Path | None:
    for path in paths:
        if path.is_file():
            return path
    return None


def find_llama_server() -> Path | None:
    configured = os.environ.get("LLAMA_SERVER")
    if configured and Path(configured).is_file():
        return Path(configured)
    found = shutil.which("llama-server")
    return Path(found) if found else None


def find_malspark() -> str:
    configured = os.environ.get("MALSPARK_BIN")
    if configured and Path(configured).is_file():
        return configured
    found = _first_file(
        ROOT / "dist" / "malspark-portable.exe",
        ROOT / "dist" / "malspark-portable" / "malspark-portable.exe",
        ROOT / ".venv" / "Scripts" / "malspark.exe",
        ROOT / ".venv" / "Scripts" / "malspark",
        ROOT / ".venv" / "bin" / "malspark",
    )
    if found:
        return str(found)
    return shutil.which("malspark") or "malspark"


def find_python() -> str:
    return os.environ.get("MALSPARK_PYTHON") or sys.executable


def find_gguf_radar() -> str | None:
    configured = os.environ.get("GGUF_RADAR_PATH")
    if configured and Path(configured).is_file():
        return configured
    found = _first_file(
        ROOT / ".venv" / "Scripts" / "gguf-radar.exe",
        ROOT / ".venv" / "Scripts" / "gguf-radar",
        ROOT / ".venv" / "bin" / "gguf-radar",
    )
    if found:
        return str(found)
    return shutil.which("gguf-radar")


def wait_for_server(port: int, timeout: int = 60) -> bool:
    for _ in range(timeout // 2):
        try:
            urllib.request.urlopen(f"http://localhost:{port}/health", timeout=2)
            return True
        except Exception:
            time.sleep(2)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Live LLM scan")
    default_model = os.environ.get("MALSPARK_LIVE_MODEL")
    parser.add_argument(
        "--model",
        type=Path,
        default=Path(default_model) if default_model else None,
        help="Model the LLM server serves (or set MALSPARK_LIVE_MODEL)",
    )
    parser.add_argument(
        "--sample",
        type=Path,
        help="File to analyze (default: the model path)",
    )
    parser.add_argument(
        "--allow-large-sample",
        action="store_true",
        help="Allow scanning the model file itself when it is larger than 1 GB",
    )
    parser.add_argument("--port", type=int, default=8080, help="Server port")
    parser.add_argument("--ctx", type=int, default=4096, help="Context size")
    parser.add_argument("--ngl", type=int, default=99, help="GPU layers")
    parser.add_argument("--output", default="scan_output.json", help="Output JSON file")
    parser.add_argument("--report", default="scan_report.md", help="Output report file")
    parser.add_argument(
        "--model-name",
        help="Model name the LLM server exposes (default: the model path)",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=5,
        help="Max analysis iterations (default: 5)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=1800,
        help="Scan timeout in seconds (default: 1800)",
    )
    args = parser.parse_args()

    if args.model is None:
        print("ERROR: --model is required (or set MALSPARK_LIVE_MODEL)", file=sys.stderr)
        return 1
    if not args.model.is_file():
        print(f"ERROR: Model not found: {args.model}", file=sys.stderr)
        return 1
    sample = args.sample or args.model
    if not sample.is_file():
        print(f"ERROR: Sample not found: {sample}", file=sys.stderr)
        return 1
    if (
        args.sample is None
        and args.model.stat().st_size > 1_000_000_000
        and not args.allow_large_sample
    ):
        print(
            "ERROR: the model is larger than 1 GB and --sample was not given; "
            "scanning the model file itself is very slow. Pass --sample <small file> "
            "or --allow-large-sample to proceed.",
            file=sys.stderr,
        )
        return 1

    llama_server = find_llama_server()
    if llama_server is None:
        print(
            "ERROR: llama-server not found; set LLAMA_SERVER or put llama-server on PATH",
            file=sys.stderr,
        )
        return 1

    model_name = args.model_name or str(args.model)

    os.environ["LLM__PROVIDER"] = "openai"
    os.environ["LLM__OPENAI__BASE_URL"] = f"http://localhost:{args.port}/v1"
    os.environ["LLM__OPENAI__API_KEY"] = "dummy"
    os.environ["LLM__OPENAI__EXPERT_MODEL"] = model_name
    os.environ["LLM__OPENAI__JUDGE_MODEL"] = model_name
    os.environ["SANDBOX__PROVIDER"] = "mock"
    os.environ["STATIC__PROVIDER"] = "ghidra"
    gguf_radar = find_gguf_radar()
    if gguf_radar:
        os.environ["GGUF_RADAR_PATH"] = gguf_radar

    print("Environment configured for local LLM:")
    print("  LLM__PROVIDER = openai")
    print(f"  LLM__OPENAI__BASE_URL = http://localhost:{args.port}/v1")
    print(f"  LLM__OPENAI__EXPERT_MODEL = {model_name}")
    print(f"  LLM__OPENAI__JUDGE_MODEL = {model_name}")
    print("  SANDBOX__PROVIDER = mock")
    print("  STATIC__PROVIDER = ghidra")
    if gguf_radar:
        print(f"  GGUF_RADAR_PATH = {gguf_radar}")

    server_proc = None
    try:
        urllib.request.urlopen(f"http://localhost:{args.port}/health", timeout=2)
        print(f"\nllama-server already running on port {args.port}")
    except Exception:
        print(f"\nStarting llama-server on port {args.port}...")
        server_proc = subprocess.Popen(
            [
                str(llama_server),
                "-m",
                str(args.model),
                "-ngl",
                str(args.ngl),
                "-c",
                str(args.ctx),
                "--port",
                str(args.port),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"Server PID: {server_proc.pid}")

        if not wait_for_server(args.port, 60):
            print("ERROR: llama-server did not become ready within 60 seconds", file=sys.stderr)
            server_proc.terminate()
            return 1
        print("llama-server ready!")

    malspark = find_malspark()
    python = find_python()
    print(f"\nUsing Python: {python}")
    print(f"Using Malspark: {malspark}")
    print(f"\nRunning malspark scan on: {sample}")
    env = os.environ.copy()
    cmd = [
        malspark,
        "scan",
        str(sample),
        "--output",
        args.output,
        "--report",
        args.report,
        "-i",
        str(args.max_iterations),
    ]
    result = subprocess.run(cmd, timeout=args.timeout, env=env)

    print(f"\nScan completed with exit code: {result.returncode}")

    if server_proc:
        print(f"Stopping llama-server (PID: {server_proc.pid})...")
        server_proc.terminate()
        try:
            server_proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server_proc.kill()

    if result.returncode == 0:
        print(f"\nOutput: {args.output}")
        print(f"Report: {args.report}")

    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
