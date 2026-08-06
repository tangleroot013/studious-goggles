import json
import subprocess
import sys

def test_cli_human_output():
    """Verify standard CLI human report output."""
    result = subprocess.run(
        [sys.executable, "penguin_diag.py"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "Production Terminal Diagnostics" in result.stdout

def test_cli_json_output():
    """Verify machine-readable JSON export structure."""
    result = subprocess.run(
        [sys.executable, "penguin_diag.py", "--json"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert "status" in data
    assert "checks" in data
    assert data["status"] == "PASS"
    assert "network_dns" in data["checks"]
    assert data["checks"]["network_dns"]["passed"] is True
