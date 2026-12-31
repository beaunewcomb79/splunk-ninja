#!/bin/bash
# Start the gateway with a clean environment.
#
# Settings come only from agent-gateway/.env, which the gateway reads itself, so
# they never reach the Claude processes it starts. Nothing from the shell or the
# Claude Code session that ran this script is passed on.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
    echo "agent-gateway/.env is missing. Copy .env.example to .env and fill it in." >&2
    exit 78
fi

exec env -i \
    HOME="$HOME" USER="${USER:-$(id -un)}" LANG="${LANG:-en_US.UTF-8}" \
    TMPDIR="${TMPDIR:-/tmp}" \
    PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
    PYTHONUNBUFFERED=1 \
    .venv/bin/python -m src
