import json
import re
from pathlib import Path

REDACT_PATTERNS = [
    re.compile(r"(key|token|secret|password)=\S+", re.I),
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
]


def redact(text: str) -> str:
    for pat in REDACT_PATTERNS:
        text = pat.sub("[REDACTED]", text)
    return text


def load_fixture(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["logs"] = [redact(x) for x in data.get("logs", [])]
    data["ticket"] = redact(data.get("ticket", ""))
    if "alerts" in data:
        data["alerts"] = [redact(x) for x in data["alerts"]]
    if isinstance(data.get("signals"), dict):
        data["signals"] = {
            k: redact(v) if isinstance(v, str) else v
            for k, v in data["signals"].items()
        }
    return data
