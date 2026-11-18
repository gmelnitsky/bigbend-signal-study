#!/bin/bash
# Gabriel's machine only: copy the working folder (~/Fall26/courses/cse5403/project) into this repo, commit, push.
set -e; cd "$(dirname "$0")/.."
git pull --rebase -q || true
rsync -a --exclude .git --exclude tools/ --exclude 'pipeline/.venv/' --exclude 'pipeline/.wrangler/' --exclude 'pipeline/build/runs/' \
  --exclude '__pycache__/' --exclude '.DS_Store' --exclude 'data/clayton-docs/concordia-phases2-5/' --exclude '.gitignore' --exclude 'REPO.md' \
  ~/Fall26/courses/cse5403/project/ ./
git add -A; git commit -qm "${1:-sync from working folder}" && git push -q && echo pushed || echo "nothing to commit"
