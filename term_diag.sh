#!/usr/bin/env bash
set -euo pipefail

echo "=== Fast Shell Environment Snapshot ==="
echo "OS Kernel:   $(uname -s -r -m)"
echo "Active Shell: ${SHELL:-/bin/bash}"
echo "User:        $(whoami)"
echo "Uptime:      $(uptime -p 2>/dev/null || uptime)"

if command -v git >/dev/null 2>&1; then
    echo "Git Version: $(git --version)"
else
    echo "Git Version: NOT INSTALLED"
fi

if command -v python3 >/dev/null 2>&1; then
    echo "Python:      $(python3 --version)"
else
    echo "Python:      NOT INSTALLED"
fi
