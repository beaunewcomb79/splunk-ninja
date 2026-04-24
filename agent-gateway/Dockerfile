# Stage 1: core — base deps only (~500MB)
# IMPORTANT: Uses python3.11 explicitly — required for claude-agent-sdk
FROM python:3.11-slim AS core

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Copy project definition
COPY pyproject.toml ./

# Install core dependencies (no extras)
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

# Copy application source
COPY src/ ./src/

# Copy entrypoint script
COPY entrypoint.sh ./

# Run as non-root user (Claude Agent SDK refuses --dangerously-skip-permissions as root)
RUN useradd -m -s /bin/bash ninja && chown -R ninja:ninja /app

# Install AWS CLI for credential refresh (cbc writes credentials, CLI validates them)
RUN pip install --no-cache-dir awscli

USER ninja

ENTRYPOINT ["bash", "/app/entrypoint.sh"]

# Stage 2: full — adds deep+nlp+causal extras (~3GB)
FROM core AS full

RUN pip install --no-cache-dir ".[deep,nlp,causal]"
