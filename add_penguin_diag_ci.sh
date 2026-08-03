#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="$HOME/github_projects/penguin-diag"

# Ensure target directory exists before entering
if [ ! -d "$TARGET_DIR" ]; then
    echo "[error] Target directory $TARGET_DIR does not exist."
    exit 1
fi

cd "$TARGET_DIR"

if [ ! -d .git ]; then
    echo "[error] $TARGET_DIR is not a git repo — run git init first"
    exit 1
fi

mkdir -p .github/workflows

if [ -f .github/workflows/ci.yml ]; then
    echo "[skip] .github/workflows/ci.yml already present, leaving as-is"
else
    cat << 'PYEOF' > .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12"]

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Python ${{ matrix.python-version }}
        uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}

      - name: Install test dependencies
        run: pip install --break-system-packages pytest pytest-cov

      - name: Run diagnostics smoke check
        run: python3 penguin_diag.py --json | python3 -m json.tool > /dev/null

      - name: Run test suite with coverage
        run: pytest tests/ -v --cov=. --cov-report=term-missing

      - name: Lint shell script
        run: |
          sudo apt-get update -qq
          sudo apt-get install -y -qq shellcheck
          shellcheck term_diag.sh
PYEOF
    echo "[ok] wrote .github/workflows/ci.yml"
fi

echo "== Local validation =="
python3 penguin_diag.py --json | python3 -m json.tool > /dev/null && echo "[ok] JSON output is valid"
pytest tests/ -q

echo "== Git =="
git add -A
if git diff --cached --quiet; then
    echo "[skip] nothing new to commit"
else
    git commit -m "ci: add GitHub Actions workflow (pytest matrix, coverage, shellcheck)"
    echo "[ok] committed"
fi

git push
echo "[ok] pushed to origin/main"
