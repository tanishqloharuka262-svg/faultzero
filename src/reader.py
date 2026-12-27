from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REDACT_PATTERNS = [
    re.compile(r"\b(?:key|token|secret|password|api_key|apikey)=\S+", re.I),
    re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]+=*", re.I),
    re.compile(
        r"\b(?:AKIA[0-9A-Z]{8,}|sk_(?:live|test)_[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{12,}|xox[baprs]-[A-Za-z0-9-]{8,})\b"
    ),
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
]


def redact(text: Any) -> str:
    if text is None:
        return ""
    value = text if isinstance(text, str) else str(text)
    for pat in REDACT_PATTERNS:
        value = pat.sub("[REDACTED]", value)
    return value


def redact_payload(raw: dict[str, Any]) -> dict[str, Any]:
    data = dict(raw) if isinstance(raw, dict) else {}
    raw_logs = data.get("logs")
    data["logs"] = [redact(x) for x in raw_logs] if isinstance(raw_logs, list) else []
    data["ticket"] = redact(data.get("ticket", ""))
    data["alert"] = redact(data.get("alert", "")) if data.get("alert") is not None else ""

    if "alerts" in data:
        raw_alerts = data.get("alerts")
        data["alerts"] = [redact(x) for x in raw_alerts] if isinstance(raw_alerts, list) else []

    raw_commits = data.get("commits")
    data["commits"] = [redact(x) for x in raw_commits] if isinstance(raw_commits, list) else []

    raw_signals = data.get("signals")
    if isinstance(raw_signals, dict):
        data["signals"] = {
            str(k): redact(v) if isinstance(v, str) else v
            for k, v in raw_signals.items()
        }
    elif "signals" in data:
        data["signals"] = {}

    return data


def load_fixture(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return redact_payload(data)
