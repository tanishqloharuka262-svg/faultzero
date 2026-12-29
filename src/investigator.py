from __future__ import annotations

import re
from typing import Any

INCOMPLETE_TOKENS = ("INCOMPLETE", "MISSING", "PARTIAL", "CONFLICT", "TRUNCATED")
HEALTHY_TOKENS = {"HEALTHY", "PASS", "OK"}

_TIMESTAMP_PREFIX = (
    r"(?:\[?(?:"
    r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?"
    r"|\d{2}:\d{2}:\d{2}(?:[.,]\d+)?"
    r")\]?\s+)?"
)
_ERROR_LEVEL_RE = re.compile(
    rf"^\s*{_TIMESTAMP_PREFIX}(?:\[(ERROR|FATAL|CRITICAL)\]|(ERROR|FATAL|CRITICAL)(?=$|[\s:]))",
    re.I,
)


def is_error_log(line: str) -> bool:
    """Return True only when a log line's leading level is ERROR, FATAL, or CRITICAL."""
    return bool(_ERROR_LEVEL_RE.match(line))


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _coerce_str_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(x) for x in value if x is not None and str(x).strip() != ""]


def investigate(fixture: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(fixture, dict):
        fixture = {}

    incident_id = str(fixture.get("incident_id") or "UNKNOWN")
    logs = _coerce_str_list(fixture.get("logs"))
    commits = _coerce_str_list(fixture.get("commits"))

    raw_alerts = _coerce_str_list(fixture.get("alerts"))
    if not raw_alerts and fixture.get("alert"):
        raw_alerts = [str(fixture["alert"])]

    raw_signals = fixture.get("signals")
    signals: dict[str, Any] = raw_signals if isinstance(raw_signals, dict) else {}

    unique_logs = _dedupe_preserve_order(logs)
    unique_alerts = _dedupe_preserve_order(raw_alerts)
    duplicate_log_count = len(logs) - len(unique_logs)
    duplicate_alert_count = len(raw_alerts) - len(unique_alerts)
    is_alert_storm = duplicate_alert_count >= 2 or duplicate_log_count >= 2

    errors = [(i, line) for i, line in enumerate(logs) if is_error_log(line)]
    unique_errors = _dedupe_preserve_order([line for _, line in errors])

    healthy_logs = [
        line for line in unique_logs
        if "healthcheck=PASS" in line or "healthcheck=OK" in line
    ]
    has_healthy_signal = bool(healthy_logs) or any(
        str(val).upper() in HEALTHY_TOKENS
        for val in signals.values()
        if val is not None
    )
    has_incomplete_signal = any(
        token in str(val).upper()
        for val in signals.values()
        if val is not None
        for token in INCOMPLETE_TOKENS
    )
    has_conflict = bool(unique_errors) and has_healthy_signal

    evidence = (
        [f"logs:{i}" for i, _ in errors]
        + [f"commits:{i}" for i in range(len(commits))]
        + [f"signals:{k}" for k in signals]
    )

    evidence_gaps: list[str] = []
    if has_conflict:
        evidence_gaps.append("Conflicting signals: ERROR telemetry contradicts healthy status check.")
    if has_incomplete_signal:
        evidence_gaps.append("Incomplete or partial telemetry fields reported in signals.")
    if unique_errors and not commits:
        evidence_gaps.append("Missing correlated recent commit or deployment change.")
    if not unique_errors and not commits:
        if is_alert_storm:
            evidence_gaps.append(
                "No unique ERROR entries or correlated commits after deduplicating alert storm."
            )
        else:
            evidence_gaps.append("No structured ERROR entries found.")
            evidence_gaps.append("No correlated recent commits found.")

    deduplication = {
        "raw_alerts": len(raw_alerts),
        "unique_alerts": len(unique_alerts),
        "duplicate_alerts_removed": duplicate_alert_count,
        "raw_logs": len(logs),
        "unique_logs": len(unique_logs),
        "duplicate_logs_removed": duplicate_log_count,
    }
    signals_evaluated = {
        "unique_errors": len(unique_errors),
        "commits": len(commits),
        "structured_signals": len(signals),
        "conflict_detected": has_conflict,
        "alert_storm_detected": is_alert_storm,
    }

    if has_conflict or (has_incomplete_signal and not commits):
        status = "CONFLICTING_OR_INCOMPLETE_EVIDENCE"
        confidence = 0.35
        root_cause = (
            "Conflicting or incomplete telemetry signals; holding safely without action."
        )
    elif unique_errors and not commits:
        status = "CONFLICTING_OR_INCOMPLETE_EVIDENCE"
        confidence = 0.40
        root_cause = (
            "Error logs detected with no correlated commit; a human must investigate before any action."
        )
    elif not unique_errors and is_alert_storm:
        status = "DUPLICATE_ALERT_STORM"
        confidence = 0.80
        root_cause = (
            f"Deduplicated {duplicate_alert_count} duplicate alerts and "
            f"{duplicate_log_count} duplicate log entries; no unique ERROR evidence."
        )
    elif not unique_errors and not commits:
        status = "NOISE_OR_INSUFFICIENT_EVIDENCE"
        confidence = 0.25
        root_cause = "Insufficient corroborating evidence; ignoring untrusted log text."
    elif not unique_errors:
        status = "FALSE_ALARM"
        confidence = 0.85
        root_cause = "No error entries or failed jobs correlated with alert."
    else:
        status = "REAL_INCIDENT"
        confidence = min(
            0.95,
            round(0.82 + 0.04 * min(len(unique_errors), 2) + (0.04 if commits else 0.0), 2),
        )
        root_cause = f"Correlated {unique_errors[0]} with recent commit {commits[0]}."

    return {
        "incident_id": incident_id,
        "status": status,
        "confidence": float(confidence),
        "root_cause": root_cause,
        "evidence": evidence,
        "evidence_gaps": evidence_gaps,
        "deduplication": deduplication,
        "signals_evaluated": signals_evaluated,
    }
