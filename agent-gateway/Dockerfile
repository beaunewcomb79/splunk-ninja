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

ENTRYPOINT ["python3.11", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8443"]

# Stage 2: full — adds deep+nlp+causal extras (~3GB)
FROM core AS full

RUN pip install --no-cache-dir ".[deep,nlp,causal]"
