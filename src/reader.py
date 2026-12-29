from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_SECRET_WORD = r"(?:key|token|secret|password|passwd|pwd)"
_SECRET_KEY_NAME_RE = re.compile(rf"^[a-z0-9_]*{_SECRET_WORD}$", re.I)

REDACT_PATTERNS = [
    re.compile(r"([a-z][a-z0-9+.-]*://[^/\s:@]+:)([^/\s@]+)(@)", re.I),
    re.compile(
        rf'(["\']?[a-z0-9_]*{_SECRET_WORD}["\']?\s*:\s*)(["\'])(?!\[REDACTED\])[^"\']+\2',
        re.I,
    ),
    re.compile(
        rf"(\b[a-z0-9_]*{_SECRET_WORD}\s*:\s*)(?![\"']|\[REDACTED\](?:$|[\s\"',;)\]}}]))(\S+)",
        re.I,
    ),
    re.compile(
        rf"(\b[a-z0-9_]*{_SECRET_WORD}=)(?!\[REDACTED\](?:$|[\s\"',;)\]}}]))\S+",
        re.I,
    ),
    re.compile(
        r"\bBearer\s+(?!\[REDACTED\](?:$|[\s\"',;)\]}]))[A-Za-z0-9\-._~+/]+=*",
        re.I,
    ),
    re.compile(
        r"\b(?:AKIA[0-9A-Z]{8,}|sk_(?:live|test)_[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{12,}|xox[baprs]-[A-Za-z0-9-]{8,})\b"
    ),
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
]

LEAK_PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    (
        "url_password",
        re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@]+:(?!\[REDACTED\](?:$|[@\s]))[^/\s@]+@", re.I),
    ),
    (
        "json_secret",
        re.compile(
            rf'(?:\\?["\'])[a-z0-9_]*{_SECRET_WORD}(?:\\?["\'])\s*:\s*\\?(["\'])(?!\[REDACTED\])[^"\'\\]+\1',
            re.I,
        ),
    ),
    (
        "colon_secret",
        re.compile(
            rf"\b[a-z0-9_]*{_SECRET_WORD}\s*:\s*(?![\"']|\[REDACTED\](?:$|[\s\"',;)\]}}]))\S+",
            re.I,
        ),
    ),
    (
        "assign_secret",
        re.compile(
            rf"\b[a-z0-9_]*{_SECRET_WORD}=(?!\[REDACTED\](?:$|[\s\"',;)\]}}]))\S+",
            re.I,
        ),
    ),
    (
        "bearer_token",
        re.compile(
            r"\bBearer\s+(?!\[REDACTED\](?:$|[\s\"',;)\]}]))[A-Za-z0-9\-._~+/]+=*",
            re.I,
        ),
    ),
    (
        "api_key",
        re.compile(
            r"\b(?:AKIA[0-9A-Z]{8,}|sk_(?:live|test)_[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{12,}|xox[baprs]-[A-Za-z0-9-]{8,})\b"
        ),
    ),
]


def find_leaks(obj: Any) -> list[tuple[str, str]]:
    """Return (label, match) tuples for any unredacted secrets or PII."""
    leaks: list[tuple[str, str]] = []
    if isinstance(obj, str):
        for label, pat in LEAK_PATTERNS:
            for match in pat.findall(obj):
                value = match if isinstance(match, str) else "".join(match)
                leaks.append((label, value))
    elif isinstance(obj, list):
        for item in obj:
            leaks.extend(find_leaks(item))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            key_str = str(k)
            if _SECRET_KEY_NAME_RE.match(key_str) and isinstance(v, str):
                if v and v != "[REDACTED]":
                    leaks.append(("secret_key_field", f"{key_str}={v}"))
            leaks.extend(find_leaks(v))
    return leaks


def redact(text: Any) -> str:
    if text is None:
        return ""
    value = text if isinstance(text, str) else str(text)
    value = REDACT_PATTERNS[0].sub(r"\1[REDACTED]\3", value)
    value = REDACT_PATTERNS[1].sub(r"\1\2[REDACTED]\2", value)
    value = REDACT_PATTERNS[2].sub(r"\1[REDACTED]", value)
    value = REDACT_PATTERNS[3].sub(r"\1[REDACTED]", value)
    for pat in REDACT_PATTERNS[4:]:
        value = pat.sub("[REDACTED]", value)
    return value


def _redact_value(value: Any, key_name: str | None = None) -> Any:
    if isinstance(value, dict):
        return {str(k): _redact_value(v, str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_value(item, key_name) for item in value]
    if isinstance(value, str):
        if key_name and _SECRET_KEY_NAME_RE.match(key_name):
            if value and value != "[REDACTED]":
                return "[REDACTED]"
            return value
        return redact(value)
    return value


def redact_payload(raw: dict[str, Any]) -> dict[str, Any]:
    data = dict(raw) if isinstance(raw, dict) else {}
    raw_logs = data.get("logs")
    data["logs"] = [_redact_value(x) for x in raw_logs] if isinstance(raw_logs, list) else []
    data["ticket"] = redact(data.get("ticket", ""))
    data["alert"] = redact(data.get("alert", "")) if data.get("alert") is not None else ""

    if "alerts" in data:
        raw_alerts = data.get("alerts")
        data["alerts"] = [_redact_value(x) for x in raw_alerts] if isinstance(raw_alerts, list) else []

    raw_commits = data.get("commits")
    data["commits"] = [_redact_value(x) for x in raw_commits] if isinstance(raw_commits, list) else []

    raw_signals = data.get("signals")
    if isinstance(raw_signals, dict):
        data["signals"] = _redact_value(raw_signals)
    elif "signals" in data:
        data["signals"] = {}

    return data


def load_fixture(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return redact_payload(data)
