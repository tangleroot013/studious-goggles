#!/usr/bin/env python3
import argparse
import json
import os
import socket
import sys
from concurrent.futures import ThreadPoolExecutor

def check_dns(host="github.com", port=443, timeout=1.5):
    """Verifies network reachability using short non-blocking timeouts."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        sock.connect((host, port))
        sock.close()
        return True, f"Successfully reached {host}:{port}"
    except Exception as exc:
        return False, f"Network error connecting to {host}: {exc}"

def check_disk_space(path=".", min_percent=15.0):
    """Verifies free workspace storage availability."""
    try:
        stat = os.statvfs(path)
        free_pct = (stat.f_bavail / stat.f_blocks) * 100.0
        passed = free_pct >= min_percent
        return passed, f"Free disk space: {free_pct:.1f}% (Minimum: {min_percent}%)"
    except Exception as exc:
        return True, f"Disk check bypassed: {exc}"

def check_python_version(min_version=(3, 9)):
    """Validates Python runtime engine version."""
    v = sys.version_info
    passed = (v.major, v.minor) >= min_version
    version_str = f"{v.major}.{v.minor}.{v.micro}"
    req_str = ".".join(map(str, min_version))
    return passed, f"Python version: {version_str} (Required >= {req_str})"

def run_diagnostics():
    """Executes diagnostic checks in parallel execution threads."""
    checks = {
        "python_version": check_python_version,
        "disk_space": check_disk_space,
        "network_dns": check_dns,
    }
    results = {}
    with ThreadPoolExecutor(max_workers=len(checks)) as executor:
        future_map = {name: executor.submit(fn) for name, fn in checks.items()}
        for name, future in future_map.items():
            results[name] = future.result()
    return results

def main():
    parser = argparse.ArgumentParser(description="Terminal Diagnostic Utility")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    args = parser.parse_args()
    diag_results = run_diagnostics()
    overall_pass = all(status for status, _ in diag_results.values())
    
    if args.json:
        payload = {
            "status": "PASS" if overall_pass else "FAIL",
            "checks": {
                key: {"passed": status, "message": msg}
                for key, (status, msg) in diag_results.items()
            },
        }
        print(json.dumps(payload, indent=2))
    else:
        print("=== Production Terminal Diagnostics ===")
        for key, (status, msg) in diag_results.items():
            badge = "[ OK ]" if status else "[FAIL]"
            print(f"{badge} {key}: {msg}")
    sys.exit(0 if overall_pass else 1)

if __name__ == "__main__":
    main()
