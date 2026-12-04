#!/bin/bash
# start_EJDH-Review for Linux: double-click this file, or run it in a terminal.
# Finds Python 3.12 or newer, then runs scripts/start.py: updates, packages, and the app.
cd "$(dirname "$0")" || exit 1
for python in python3.14 python3.13 python3.12 python3; do
    if command -v "$python" >/dev/null 2>&1 && "$python" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
        exec "$python" scripts/start.py
    fi
done
echo "Python 3.12 or newer was not found. Install it (for example: sudo apt install python3 python3-venv), then start again."
read -r -p "Press Enter to close."
