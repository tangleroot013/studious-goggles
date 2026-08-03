#!/usr/bin/env bash
# term_diag.sh — Diagnostic tool for Debian (penguin)

python3 - << 'INNER_PY'
import subprocess, os, sys, json, socket

def run(cmd):
    try:
        r = subprocess.run(cmd, shell=True, executable="/bin/bash", capture_output=True, text=True, timeout=5)
        return (r.stdout or r.stderr).strip() or "N/A"
    except Exception as e:
        return f"Error: {e}"

print("="*60)
print(" PENGUIN CONTAINER DIAGNOSTIC ")
print("="*60)
print(f"OS: {run('cat /etc/os-release | grep PRETTY_NAME | cut -d= -f2')}")
print(f"Kernel: {run('uname -mrs')}")
print(f"Shell: {os.environ.get('SHELL')}")
print(f"Python: {run('python3 --version')}")
print(f"Node: {run('node --version')}")
print("="*60)
INNER_PY
