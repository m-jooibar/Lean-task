#!/bin/sh
set -eu
exec python3 "${HOME}/.agents/skills/lean-task/scripts/dashboard.py" "$@"
