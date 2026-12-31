"""Readiness checks behind ``GET /ui/ready`` and the block on new builds."""

from __future__ import annotations

import asyncio
import json
import logging
import pathlib
import time
import tomllib
from typing import Any

import claude_agent_sdk
import httpx

from src.config import SplunkConfig
from src.pipeline.models import sdk_env

logger = logging.getLogger("ninja.ready")

KV_STORE_FIX = (
    "Restart Splunk from your signed-in Mac desktop: "
    "/opt/splunk/bin/splunk restart"
)
_CLAUDE_CACHE_S = 300.0


def bundled_claude() -> pathlib.Path:
    """The Claude Code binary shipped with the SDK, which the SDK also uses."""
    return pathlib.Path(claude_agent_sdk.__file__).parent / "_bundled" / "claude"


def _check(state: str, message: str, *, required: bool = True, fix: str | None = None,
           details: dict | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"state": state, "required": required, "message": message, "fix": fix}
    if details is not None:
        out["details"] = details
    return out


class Readiness:
    """Runs the checks. ``delivery_stats`` returns the log-delivery counters."""

    def __init__(self, splunk: SplunkConfig, delivery_stats=None) -> None:
        self._splunk = splunk
        self._delivery_stats = delivery_stats
        self._started = time.monotonic()
        self._claude: tuple[float, dict] | None = None

    async def report(self) -> dict[str, Any]:
        (kv, splunk), claude = await asyncio.gather(self._splunk_checks(), self._claude_check())
        checks = {
            "kv_store": kv,
            "splunk": splunk,
            "log_delivery": self._delivery_check(),
            "claude": claude,
        }
        return {
            "ready": not any(c["required"] and c["state"] == "error" for c in checks.values()),
            "checks": checks,
            "versions": versions(),
            "uptime_s": round(time.monotonic() - self._started),
        }

    async def _splunk_checks(self) -> tuple[dict, dict]:
        """Return (kv_store, splunk). KV Store cannot be judged when Splunk is down."""
        cfg = self._splunk
        unknown = _check("error", "KV Store cannot be checked while Splunk is unreachable.")
        try:
            async with httpx.AsyncClient(verify=cfg.verify_ssl, timeout=8.0) as client:
                res = await client.get(
                    f"https://{cfg.host}:{cfg.rest_port}/services/kvstore/status",
                    params={"output_mode": "json"},
                    auth=(cfg.username, cfg.password),
                )
        except httpx.HTTPError as exc:
            return unknown, _check(
                "error", f"Splunk does not answer ({type(exc).__name__}).",
                fix="Start Splunk: /opt/splunk/bin/splunk start",
            )
        if res.status_code != 200:
            return unknown, _check(
                "error", f"Splunk refused the gateway's sign-in (HTTP {res.status_code}).",
                fix="Check SPLUNK_USERNAME and SPLUNK_PASSWORD in agent-gateway/.env.",
            )
        ok = _check("ok", "Splunk is reachable.")
        try:
            status = res.json()["entry"][0]["content"]["current"]["status"]
        except (ValueError, KeyError, IndexError, TypeError):
            status = "unknown"
        if status == "ready":
            return _check("ok", "KV Store is ready."), ok
        return _check(
            "error",
            f"Splunk's KV Store is not running (status: {status}). "
            "Builds cannot be saved until it is.",
            fix=KV_STORE_FIX,
        ), ok

    def _delivery_check(self) -> dict:
        if self._delivery_stats is None:
            return _check("warn", "Log delivery to Splunk is not set up.", required=False)
        stats = self._delivery_stats()
        if stats.get("failing"):
            return _check(
                "warn", "Splunk is not accepting the gateway's logs. They are kept on disk "
                "and sent when it recovers.", required=False, details=stats,
            )
        if stats.get("last_error") and not stats.get("sent"):
            return _check(
                "warn", f"No logs reach Splunk: {stats['last_error']}.",
                required=False, fix="Set SPLUNK_HEC_TOKEN in agent-gateway/.env.", details=stats,
            )
        if stats.get("dropped"):
            return _check(
                "warn", f"{stats['dropped']} log events were lost since the gateway started.",
                required=False, details=stats,
            )
        return _check("ok", "Logs reach Splunk.", required=False, details=stats)

    async def _claude_check(self) -> dict:
        now = time.monotonic()
        if self._claude and now - self._claude[0] < _CLAUDE_CACHE_S:
            return self._claude[1]
        result = await self._ask_claude()
        # Cache only a good answer, so signing in again shows up at once.
        self._claude = (now, result) if result["state"] == "ok" else None
        return result

    async def _ask_claude(self) -> dict:
        fix = "In a terminal, run: claude auth login (or claude setup-token)"
        if sdk_env()["ANTHROPIC_API_KEY"]:
            return _check("ok", "Claude uses the configured API key.")
        try:
            proc = await asyncio.create_subprocess_exec(
                str(bundled_claude()), "auth", "status", "--json",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                out, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                return _check("warn", "Claude's sign-in could not be checked in time.")
            signed_in = bool(json.loads(out or b"{}").get("loggedIn"))
        except (OSError, ValueError) as exc:
            logger.warning("Claude sign-in check failed: %s", exc)
            return _check("error", "Claude Code could not be started.", fix=fix)
        if not signed_in:
            return _check("error", "Claude is signed out, so agents cannot run.", fix=fix)
        return _check("ok", "Claude is signed in.")


def versions() -> dict[str, str]:
    from claude_agent_sdk._cli_version import __cli_version__

    return {
        "app": app_version(),
        "sdk": claude_agent_sdk.__version__,
        "claude_code": __cli_version__,
    }


def app_version() -> str:
    """The gateway's own version. It runs from its checkout, so read pyproject.toml."""
    pyproject = pathlib.Path(__file__).resolve().parent.parent / "pyproject.toml"
    try:
        return tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return "unknown"
