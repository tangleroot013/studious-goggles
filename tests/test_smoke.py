"""Smoke tests for penguin_diag.py — verify it runs and produces valid JSON."""
import json
import subprocess
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "penguin_diag.py"


def test_json_output_is_valid():
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--json"],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    for key in ("system", "network", "shell", "prompt", "packages", "toolchain", "power_tools", "findings"):
        assert key in data


def test_human_output_runs():
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0
    assert "PENGUIN CONTAINER DIAGNOSTIC" in result.stdout
