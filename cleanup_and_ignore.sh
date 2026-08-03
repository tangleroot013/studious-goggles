#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="$HOME/github_projects/penguin-diag"
cd "$TARGET_DIR"

SCRIPTS=(add_penguin_diag_ci.sh fix_readme_badge.sh setup_complete_repository.sh)

echo "== Step 1: untrack and delete one-off setup scripts =="
for f in "${SCRIPTS[@]}"; do
    if git ls-files --error-unmatch "$f" >/dev/null 2>&1; then
        git rm -f "$f" >/dev/null
        echo "[ok] removed $f from git + disk"
    elif [ -f "$f" ]; then
        rm -f "$f"
        echo "[ok] removed leftover local $f (was never tracked)"
    else
        echo "[skip] $f not found"
    fi
done

echo "== Step 2: gitignore the pattern so future one-off scripts don't get swept in =="
GITIGNORE_RULE="fix_*.sh
add_*.sh
setup_complete_repository.sh"

if grep -qF "fix_*.sh" .gitignore 2>/dev/null; then
    echo "[skip] .gitignore rule already present"
else
    printf "\n# one-off local setup/fix scripts — never tracked\n%s\n" "$GITIGNORE_RULE" >> .gitignore
    echo "[ok] appended one-off-script pattern to .gitignore"
fi

echo "== Step 3: git =="
git add -A
if git diff --cached --quiet; then
    echo "[skip] nothing new to commit"
else
    git commit -m "chore: remove one-off setup scripts, gitignore the pattern"
    echo "[ok] committed"
fi

git push
echo "[ok] pushed to origin/main"
