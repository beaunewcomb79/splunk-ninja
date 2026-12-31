"""Run the gateway: ``python -m src``. Address and port come from the settings."""

import uvicorn

from src.config import get_settings

if __name__ == "__main__":
    gateway = get_settings().gateway
    uvicorn.run("src.main:app", host=gateway.bind, port=gateway.port, timeout_graceful_shutdown=10)
