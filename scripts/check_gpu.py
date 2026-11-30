"""Check for available GPU backends for llama.cpp.

Usage:
    python scripts/check_gpu.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def check_nvidia() -> bool:
    try:
        result = subprocess.run(["nvidia-smi"], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            # Extract GPU name
            for line in result.stdout.splitlines():
                if "NVIDIA" in line or "GeForce" in line or "RTX" in line or "GTX" in line or "Quadro" in line or "Tesla" in line:
                    print(f"  NVIDIA GPU: {line.strip()}")
                    return True
            print("  NVIDIA: nvidia-smi found but no GPU name parsed")
            return True
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return False


def check_amd() -> bool:
    # Check for ROCm on Linux
    if shutil.which("rocm-smi"):
        return True
    # Check Windows registry for AMD GPU
    if sys.platform == "win32":
        try:
            import winreg

            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}")
            i = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(key, i)
                    subkey = winreg.OpenKey(key, subkey_name)
                    try:
                        provider = winreg.QueryValueEx(subkey, "ProviderName")[0]
                        if "AMD" in provider or "Radeon" in provider:
                            print(f"  AMD GPU detected: {provider}")
                            return True
                    except FileNotFoundError:
                        pass
                    i += 1
                except OSError:
                    break
        except Exception:
            pass
    return False


def check_intel() -> bool:
    if sys.platform == "win32":
        try:
            import winreg

            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}")
            i = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(key, i)
                    subkey = winreg.OpenKey(key, subkey_name)
                    try:
                        provider = winreg.QueryValueEx(subkey, "ProviderName")[0]
                        if "Intel" in provider or "Arc" in provider:
                            print(f"  Intel GPU detected: {provider}")
                            return True
                    except FileNotFoundError:
                        pass
                    i += 1
                except OSError:
                    break
        except Exception:
            pass
    return False


def check_vulkan() -> bool:
    return shutil.which("vulkaninfo") is not None or os.environ.get("VULKAN_SDK") is not None


def main() -> int:
    print("GPU Backend Detection:\n")

    found = False
    if check_nvidia():
        print("  -> Use: llama-server -ngl 99 (CUDA)")
        found = True
    if check_amd():
        print("  -> Use: llama-server -ngl 99 (ROCm/Vulkan)")
        found = True
    if check_intel():
        print("  -> Use: llama-server -ngl 99 (SYCL/Vulkan)")
        found = True
    if check_vulkan():
        print("  Vulkan SDK/runtime detected")
        found = True

    if not found:
        print("  No GPU detected. Using CPU only.")
        print("  -> Use: llama-server (no -ngl)")

    # Check llama.cpp build
    llama = os.environ.get("LLAMA_CLI_PATH") or shutil.which("llama-cli")
    if llama:
        print(f"\nllama-cli: {llama}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
