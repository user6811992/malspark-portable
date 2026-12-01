"""Live LLM scan: start llama-server and run a real scan (no --mock).

Usage:
    python scripts/live_scan.py
    python scripts/live_scan.py --model "D:\\AiModels\\Uncensored\\Qwen3-1.7B-Q8_0.gguf"
    python scripts/live_scan.py --model "D:\\AiModels\\Uncensored\\LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf" --port 8080
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

LLAMA_SERVER = Path(r"C:\Users\poonjab\AppData\Local\AegisAi Harness\data\backends\llama.cpp\llama-server.exe")
MALSPARK = Path(r"C:\Users\poonjab\AppData\Local\Temp\opencode\malspark-portable\dist\malspark-portable.exe")
DEFAULT_MODEL = Path(r"D:\AiModels\Uncensored\LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf")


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
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL, help="Model file to scan")
    parser.add_argument("--port", type=int, default=8080, help="Server port")
    parser.add_argument("--ctx", type=int, default=4096, help="Context size")
    parser.add_argument("--ngl", type=int, default=99, help="GPU layers")
    parser.add_argument("--output", default="scan_output.json", help="Output JSON file")
    parser.add_argument("--report", default="scan_report.md", help="Output report file")
    args = parser.parse_args()

    if not LLAMA_SERVER.is_file():
        print(f"ERROR: llama-server not found at {LLAMA_SERVER}", file=sys.stderr)
        return 1
    if not args.model.is_file():
        print(f"ERROR: Model not found: {args.model}", file=sys.stderr)
        return 1

    # Check if server already running
    server_proc = None
    try:
        urllib.request.urlopen(f"http://localhost:{args.port}/health", timeout=2)
        print(f"llama-server already running on port {args.port}")
    except Exception:
        print(f"Starting llama-server on port {args.port}...")
        server_proc = subprocess.Popen(
            [str(LLAMA_SERVER), "-m", str(args.model), "-ngl", str(args.ngl), "-c", str(args.ctx), "--port", str(args.port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"Server PID: {server_proc.pid}")

        if not wait_for_server(args.port, 60):
            print("ERROR: llama-server did not become ready within 60 seconds", file=sys.stderr)
            server_proc.terminate()
            return 1
        print("llama-server ready!")

    # Run the scan
    print(f"\nRunning malspark scan on: {args.model}")
    result = subprocess.run(
        [str(MALSPARK), "scan", str(args.model), "--output", args.output, "--report", args.report],
        timeout=600,
    )

    print(f"\nScan completed with exit code: {result.returncode}")

    # Cleanup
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
