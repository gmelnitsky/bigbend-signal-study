#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python=.venv/bin/python
if [ ! -x "$python" ]; then
  python3 -m venv .venv
  "$python" -m pip install -r requirements.txt
fi
exec "$python" -X utf8 run_all.py "$@"
