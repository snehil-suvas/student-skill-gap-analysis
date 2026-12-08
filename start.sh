#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ -x ".venv/bin/python" ]; then
    PY_CMD=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    PY_CMD="python3"
elif command -v python >/dev/null 2>&1; then
    PY_CMD="python"
else
    echo "Python 3.10+ is required. Please install Python and try again."
    exit 1
fi

if [ -f ".env" ]; then
    "$PY_CMD" database/setup_db.py --if-needed >/dev/null 2>&1 || true
fi

export OPEN_BROWSER=true
"$PY_CMD" run.py
