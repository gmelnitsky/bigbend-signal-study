#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python=.venv/bin/python
if [ ! -x "$python" ]; then
  python3.12 -m venv .venv
fi
"$python" -m pip install -r requirements.txt
exec "$python" -X utf8 run_all.py "$@"
