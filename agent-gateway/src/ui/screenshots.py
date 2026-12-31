"""Dashboard screenshot capture and storage.

Two capture methods:
  - Playwright: server-side headless Chromium logs into Splunk and screenshots.
  - Selfie: browser-side (html-to-image) — client POSTs the PNG bytes here.

Both store PNGs at ``<project_root>/screenshots/<hash_id>--<method>.png``.
A single GET endpoint serves them back.
"""

from __future__ import annotations

import base64
import logging
import pathlib
import re
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from starlette.responses import FileResponse, Response

from src.config import get_settings
from src.ui.session import manager_of

logger = logging.getLogger("ninja.ui.screenshots")

screenshots_router = APIRouter(prefix="/ui/screenshots", tags=["ui-screenshots"])

_HASH_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_METHODS: tuple[str, ...] = ("playwright", "selfie")


# ── Auth (mirror ui_router pattern) ─────────────────────────────────────────

async def _verify_token(authorization: str | None = None) -> None:
    from fastapi import Header
    return None


# Re-use the existing UI auth dep so headers stay consistent.
from src.ui.router import _verify_ui_token  # noqa: E402


# ── Helpers ─────────────────────────────────────────────────────────────────

def _screenshots_dir(request: Request) -> pathlib.Path:
    d = pathlib.Path(manager_of(request).project_root) / "screenshots"
    d.mkdir(parents=True, exist_ok=True, mode=0o775)
    return d


def _safe_hash(hash_id: str) -> str:
    if not _HASH_RE.fullmatch(hash_id):
        raise HTTPException(status_code=400, detail=f"invalid hash_id: {hash_id!r}")
    return hash_id


def _path_for(dir_: pathlib.Path, hash_id: str, method: str) -> pathlib.Path:
    return dir_ / f"{hash_id}--{method}.png"


# ── Models ──────────────────────────────────────────────────────────────────

class PlaywrightRequest(BaseModel):
    hash_id: str
    url: str               # e.g. http://splunk:8000/en-US/app/Splunk_Ninja/<view>
    wait_ms: int = 8000    # extra wait after networkidle for viz render


class SelfieUpload(BaseModel):
    hash_id: str
    png_b64: str           # base64-encoded PNG bytes (no data: prefix)


def _is_splunk_web(url: str) -> bool:
    """The capture types the Splunk password into the page, so only Splunk Web may be opened."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}" in get_settings().gateway.cors_origins


# ── Playwright capture ──────────────────────────────────────────────────────

async def _playwright_capture(url: str, out_path: pathlib.Path, wait_ms: int) -> None:
    """Headless Chromium → log into Splunk → navigate → full-page PNG."""
    from playwright.async_api import async_playwright

    settings = get_settings()
    user = settings.splunk.username or "admin"
    pw = settings.splunk.password
    if not pw:
        raise HTTPException(
            status_code=500,
            detail="SPLUNK_PASSWORD not configured — Playwright cannot log in",
        )

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox"])
        try:
            context = await browser.new_context(
                viewport={"width": 1600, "height": 1000},
                ignore_https_errors=True,
            )
            page = await context.new_page()

            # Splunk Web login: navigate to target URL → redirected to /account/login
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            # If login form is visible, fill it.
            try:
                await page.wait_for_selector("input[name='username']", timeout=3000)
                if not _is_splunk_web(page.url):  # it may have been redirected
                    raise HTTPException(status_code=400, detail="The page left Splunk Web")
                await page.fill("input[name='username']", user)
                await page.fill("input[name='password']", pw)
                await page.click("input[type='submit'], button[type='submit']")
                await page.wait_for_load_state("domcontentloaded", timeout=30000)
            except HTTPException:
                raise
            except Exception:
                pass  # already logged in (cookie reused) — fine

            # Re-navigate to the dashboard URL after login
            if "login" in page.url or page.url != url:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)

            try:
                await page.wait_for_load_state("networkidle", timeout=20000)
            except Exception:
                pass
            await page.wait_for_timeout(wait_ms)
            await page.screenshot(path=str(out_path), full_page=True)
        finally:
            await browser.close()


# ── Endpoints ───────────────────────────────────────────────────────────────

@screenshots_router.post("/playwright", dependencies=[Depends(_verify_ui_token)])
async def capture_playwright(body: PlaywrightRequest, request: Request) -> dict:
    """Run a headless Playwright job to screenshot the given URL.

    Blocks until the screenshot is written (typically 10-20s).
    """
    if not _is_splunk_web(body.url):
        raise HTTPException(status_code=400, detail="Only pages of the configured Splunk Web can be captured")
    hash_id = _safe_hash(body.hash_id)
    out_dir = _screenshots_dir(request)
    out_path = _path_for(out_dir, hash_id, "playwright")
    try:
        await _playwright_capture(body.url, out_path, body.wait_ms)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Playwright capture failed for %s", hash_id)
        raise HTTPException(status_code=500, detail=f"capture failed: {exc}") from exc

    return {
        "status": "ok",
        "method": "playwright",
        "hash_id": hash_id,
        "size_bytes": out_path.stat().st_size,
    }


@screenshots_router.post("/selfie", dependencies=[Depends(_verify_ui_token)])
async def upload_selfie(body: SelfieUpload, request: Request) -> dict:
    """Accept a browser-captured PNG (base64) and store it on disk."""
    hash_id = _safe_hash(body.hash_id)
    try:
        png_bytes = base64.b64decode(body.png_b64, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"invalid base64: {exc}") from exc

    if len(png_bytes) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="screenshot too large (>25MB)")

    out_dir = _screenshots_dir(request)
    out_path = _path_for(out_dir, hash_id, "selfie")
    out_path.write_bytes(png_bytes)
    return {
        "status": "ok",
        "method": "selfie",
        "hash_id": hash_id,
        "size_bytes": len(png_bytes),
    }


@screenshots_router.get("/{hash_id}--{method}.png")
async def serve_screenshot(hash_id: str, method: str, request: Request) -> Response:
    """Serve a stored screenshot. No auth — image is referenced by hash_id."""
    if method not in _METHODS:
        raise HTTPException(status_code=400, detail="invalid method")
    hash_id = _safe_hash(hash_id)
    out_dir = _screenshots_dir(request)
    path = _path_for(out_dir, hash_id, method)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="screenshot not found")
    return FileResponse(
        path,
        media_type="image/png",
        headers={"Cache-Control": "no-cache"},
    )


@screenshots_router.get("/{hash_id}/status")
async def screenshot_status(hash_id: str, request: Request) -> dict:
    """Report which methods have a stored screenshot for this build."""
    hash_id = _safe_hash(hash_id)
    out_dir = _screenshots_dir(request)
    return {
        m: _path_for(out_dir, hash_id, m).is_file()
        for m in _METHODS
    }
