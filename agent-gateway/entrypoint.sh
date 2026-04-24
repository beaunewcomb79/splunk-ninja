#!/bin/bash
# Gateway entrypoint — validate AWS credentials, then run uvicorn.
#
# AWS credentials are mounted from the host (~/.aws:/home/ninja/.aws:ro).
# The HOST is responsible for refreshing credentials via cbc.
# This entrypoint validates they exist and warns if missing.

AWS_CREDS="/home/ninja/.aws/credentials"

# ── Validate AWS credentials ──
if [ -f "$AWS_CREDS" ]; then
    if grep -q "aws_access_key_id" "$AWS_CREDS" 2>/dev/null; then
        echo "[entrypoint] AWS credentials found (profile: ${AWS_PROFILE:-default})"
    else
        echo "[entrypoint] WARNING: AWS credentials file exists but has no keys — run cbc on the host"
    fi
else
    echo "[entrypoint] WARNING: No AWS credentials mounted — Claude Agent SDK (Bedrock) will not work"
    echo "[entrypoint]   Mount with: -v ~/.aws:/home/ninja/.aws:ro"
fi

# ── Validate Claude config ──
if [ -f "/home/ninja/.claude.json" ]; then
    echo "[entrypoint] Claude config found"
else
    echo "[entrypoint] WARNING: No .claude.json mounted — Claude CLI may not initialize"
fi

# ── Start the gateway ──
exec python3.11 -m uvicorn src.main:app --host 0.0.0.0 --port 8443
