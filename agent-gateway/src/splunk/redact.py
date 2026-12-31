"""Removes secrets from anything the gateway records.

When in doubt this hides too much rather than too little: a word lost from a log
line is cheaper than a password kept in an index.
"""

from __future__ import annotations

import json
import re
import threading
from typing import Any
from urllib.parse import quote

MASK = "***"

_SECRET_KEY = re.compile(
    r"passw(?:or)?d|passphrase|secret|authorization|api_?key|private_?key|access_?key"
    r"|session_?key|cookie|credential"
)
_TOKEN_KEY = re.compile(r"(?:^|_)token(?:_|$)")
_CAMEL_HUMP = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")

_Q = r"""\\?["']?"""  # an optional quote, which may be escaped inside a JSON string
_NAMES = (
    r"(?:passw(?:or)?d|_pass|passphrase|secret|api[_-]?key|private[_-]?key"
    r"|access[_-]?key|session[_-]?key|cookie|credentials?|token)"
)
# The length limits keep each pattern fast on long input.
_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Authorization: <scheme> <value>, in a header, a dict or a JSON string
    (re.compile(rf"(?i)(authorization{_Q}\s*[:=]\s*{_Q}(?:(?:basic|bearer|splunk|digest)\s+)?)"
                r"""[^\s"'\\,;}]+"""), rf"\1{MASK}"),
    (re.compile(r"(?i)\b(bearer\s+)[\w.~+/=-]{6,}"), rf"\1{MASK}"),
    (re.compile(r"(?i)\b(splunk\s+)[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"), rf"\1{MASK}"),
    (re.compile(r"sk-ant-[\w-]+"), MASK),
    # curl -u user:password, quoted or not
    (re.compile(r"""((?:^|\s)(?:-u|--user)[\s=]*)"""
                r"""(?:"[^"\n:]{1,128}:[^"\n]{1,256}"|'[^'\n:]{1,128}:[^'\n]{1,256}'"""
                r"""|[^\s:]{1,128}:\S+)"""), rf"\1{MASK}"),
    # user:password@host, with or without a scheme
    (re.compile(r"([\w.%+-]{1,64}:)[^\s@/]{1,128}(@[\w\[])"), rf"\1{MASK}\2"),
    # password=..., "token": "...", --api-key ...  Token counts such as
    # "input_tokens": 5 do not match, because of their plural.
    (re.compile(rf"(?i)({_NAMES}{_Q}\s*[=:]\s*)"
                r"""(?:\\?"[^"\\]*\\?"|\\?'[^'\\]*\\?'|[^\s"'\\,;&)}\]]+)"""), rf"\1{MASK}"),
    (re.compile(rf"(?i)(--{_NAMES}\s+)\S+"), rf"\1{MASK}"),
]

# Shorter values would blank out ordinary words.
_MIN_SECRET_LENGTH = 4
_known: tuple[str, ...] = ()
_known_lock = threading.Lock()


def register_secret(value: str) -> None:
    """Hide this exact value wherever it appears, also URL-encoded or JSON-escaped."""
    global _known
    if not value or len(value) < _MIN_SECRET_LENGTH:
        return
    forms = {value, quote(value, safe=""), json.dumps(value)[1:-1]}
    with _known_lock:
        # Longest first, so a secret that contains another is replaced whole.
        _known = tuple(sorted(forms.union(_known), key=len, reverse=True))


def redact(value: Any) -> Any:
    """Return a copy of ``value`` that holds only JSON types and no secrets."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, dict):
        return {
            _scrub(str(key)): MASK if _is_secret(str(key), item) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set, frozenset)):
        return [redact(item) for item in value]
    return _scrub(str(value))


def _is_secret(key: str, item: Any) -> bool:
    if item is None or isinstance(item, bool):
        return False
    name = _CAMEL_HUMP.sub("_", key).lower().replace("-", "_").replace(".", "_")
    if _SECRET_KEY.search(name):
        return True
    # A number under a "token" key is a count, never a credential.
    return bool(_TOKEN_KEY.search(name)) and not isinstance(item, (int, float))


def _scrub(text: str) -> str:
    for secret in _known:
        text = text.replace(secret, MASK)
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text
