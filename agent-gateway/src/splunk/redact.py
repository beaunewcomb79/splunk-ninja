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
    r"|session_?key|cookie|credential|(?:^|_)(?:pass|pwd|auth)$"
)
_TOKEN_KEY = re.compile(r"(?:^|_)token(?:_|$)")
_CAMEL_HUMP = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")

_Q = r"""\\?["']?"""  # an optional quote, which may be escaped inside a JSON string
_NAMES = (
    r"(?:passw(?:or)?d|_pass|pwd|passphrase|secret|api[_-]?key|private[_-]?key"
    r"|access[_-]?key|session[_-]?key|cookie|credentials?|token)"
)
# A quoted value, plain or inside a JSON string. An escaped quote does not end it,
# and a value whose end was cut off is hidden to the end of the text.
_QUOTED = (
    r"""(?:"(?:\\.|[^"\\])*"?|'(?:\\.|[^'\\])*'?"""
    r"""|\\"(?:\\\\(?:\\.|[^"\\])|\\[^"\\]|[^"\\])*(?:\\")?"""
    r"""|\\'(?:\\\\(?:\\.|[^'\\])|\\[^'\\]|[^'\\])*(?:\\')?)"""
)
# An unquoted value. Punctuation ends it, unless more of a value follows directly
# (ab,cd) that is not the next name=value pair.
_BARE = r"""(?:[^\s"'\\,;&)}\]]|\S(?=[\w!@#$%^*])(?![\w.-]+=))+"""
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
    # scheme://user:password@host, where the password may hold "/" and "@". Digits up
    # to a slash are a port, as in https://host:8089/users/me@example.com
    (re.compile(r"(://[^\s:/@]{0,64}:)(?!\d{1,5}[/?#])"
                r"[^\s@]{1,256}(?:@[^\s@/]{1,128})*(@[\w\[])"), rf"\1{MASK}\2"),
    # user:password@host
    (re.compile(r"([\w.%+-]{1,64}:)[^\s/]{1,128}(@[\w\[])"), rf"\1{MASK}\2"),
    # A Cookie header holds several cookies: hide the rest of the line, or of the
    # quoted string that holds the header.
    (re.compile(r"""(?i)(cookie\s*:\s*)(?:[^\s"'\\](?:[^\r\n"'\\]|(?<==)["'][^"'\r\n]*["']?)*)"""),
     rf"\1{MASK}"),
    # password=..., "token": "...", --api-key ...  Token counts such as
    # "input_tokens": 5 do not match, because of their plural.
    (re.compile(rf"(?is)({_NAMES}{_Q}\s*[=:]\s*)(?:{_QUOTED}|{_BARE})"), rf"\1{MASK}"),
    (re.compile(rf"(?is)(--(?:[\w-]{{1,64}}-)?{_NAMES}\s+)(?:{_QUOTED}|\S+)"), rf"\1{MASK}"),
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
    return _clean(value, hide_text=False)


def _clean(value: Any, hide_text: bool) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, dict):
        return {_scrub(str(key)): _clean_item(str(key), item, hide_text)
                for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        cleaned, after_flag = [], False
        for item in value:
            cleaned.append(MASK if after_flag else _clean(item, hide_text))
            # In an argument list the secret is the item after its flag.
            after_flag = isinstance(item, str) and _is_secret_flag(item)
        return cleaned
    return MASK if hide_text else _scrub(str(value))


def _clean_item(key: str, item: Any, hide_text: bool) -> Any:
    name = _normalise(key)
    if _SECRET_KEY.search(name) and item is not None and not isinstance(item, bool):
        return MASK
    # Numbers under a "token" key are counts, never credentials.
    return _clean(item, hide_text or bool(_TOKEN_KEY.search(name)))


def _is_secret_flag(text: str) -> bool:
    if not re.fullmatch(r"--[\w-]{1,64}", text):
        return False
    name = _normalise(text.lstrip("-"))
    return bool(_SECRET_KEY.search(name) or _TOKEN_KEY.search(name))


def _normalise(key: str) -> str:
    """api-key, apiKey and API.KEY all become api_key."""
    return _CAMEL_HUMP.sub("_", key).lower().replace("-", "_").replace(".", "_")


def _scrub(text: str) -> str:
    for secret in _known:
        text = text.replace(secret, MASK)
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text
