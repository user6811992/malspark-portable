"""Check if required ports are available.

Usage:
    python scripts/check_ports.py
    python scripts/check_ports.py --ports 8080 8000 3000
"""

from __future__ import annotations

import argparse
import socket


def check_port(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            return s.connect_ex(("127.0.0.1", port)) != 0
    except Exception:
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Check port availability")
    parser.add_argument("--ports", nargs="*", type=int, default=[8080, 8000, 3000, 9000])
    args = parser.parse_args()

    print("Port availability:")
    all_free = True
    for port in args.ports:
        free = check_port(port)
        status = "FREE" if free else "IN USE"
        if not free:
            all_free = False
        print(f"  {port:5d}  {status}")

    return 0 if all_free else 1


if __name__ == "__main__":
    raise SystemExit(main())
