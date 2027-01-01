#!/bin/bash
set -eu
script="$HOME/.agents/skills/lean-task/scripts/dashboard.py"
for python in /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 "$(command -v python3 || true)"; do
    if [ -x "$python" ] && "$python" -c 'import sys,sqlite3;sys.exit(sys.version_info < (3,9))' >/dev/null 2>&1; then
        exec "$python" "$script" "$@"
    fi
done
echo "Python 3.9+ was not found. Run the Lean Task installer first." >&2
exit 1
