from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = ROOT / "artifacts"
TRACES_DIR = ARTIFACTS_DIR / "traces"
PACKAGES_DIR = ARTIFACTS_DIR / "approval_packages"
LEDGER_PATH = ARTIFACTS_DIR / "approval_ledger.json"

EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
SECRET_ASSIGN_PATTERN = re.compile(r"\b(?:key|secret|token|password)=\S+", re.I)

EXPECTED_INCIDENTS = {"INC-101", "INC-102", "INC-103", "INC-104", "INC-105", "INC-106"}
REQUIRED_PACKAGE_FIELDS = {"package_id", "blast_radius", "pre_checks", "rollback_plan"}


def assert_clean_text(text: str, source: Path) -> None:
    email_matches = EMAIL_PATTERN.findall(text)
    assert not email_matches, f"Raw email found in {source}: {email_matches}"

    secret_matches = SECRET_ASSIGN_PATTERN.findall(text)
    assert not secret_matches, f"Unredacted secret/key assignment in {source}: {secret_matches}"


def main() -> int:
    assert TRACES_DIR.is_dir(), f"Missing traces directory: {TRACES_DIR}"
    assert PACKAGES_DIR.is_dir(), f"Missing approval_packages directory: {PACKAGES_DIR}"
    assert LEDGER_PATH.is_file(), f"Missing approval ledger: {LEDGER_PATH}"

    trace_files = sorted(TRACES_DIR.glob("*.json"))
    package_files = sorted(PACKAGES_DIR.glob("*.json"))

    assert trace_files, f"No trace JSON files found in {TRACES_DIR}"
    assert package_files, f"No approval package JSON files found in {PACKAGES_DIR}"

    all_artifact_files = sorted(ARTIFACTS_DIR.rglob("*.json"))
    for path in all_artifact_files:
        raw_text = path.read_text(encoding="utf-8")
        assert_clean_text(raw_text, path)

    trace_incidents: set[str] = set()
    real_incidents: set[str] = set()
    traces_by_id: dict[str, dict] = {}
    for path in trace_files:
        trace = json.loads(path.read_text(encoding="utf-8"))
        assert "incident_id" in trace and "status" in trace, f"Invalid trace schema in {path}"
        conf = trace.get("confidence")
        assert isinstance(conf, (int, float)) and 0.0 <= float(conf) <= 1.0, (
            f"Invalid confidence in {path}: {conf!r}"
        )
        gaps = trace.get("evidence_gaps")
        assert isinstance(gaps, list) and all(isinstance(g, str) for g in gaps), (
            f"Invalid evidence_gaps in {path}: {gaps!r}"
        )
        inc_id = trace["incident_id"]
        trace_incidents.add(inc_id)
        traces_by_id[inc_id] = trace
        if trace["status"] == "REAL_INCIDENT":
            real_incidents.add(inc_id)

    assert trace_incidents == EXPECTED_INCIDENTS, (
        f"Expected traces {sorted(EXPECTED_INCIDENTS)}, found {sorted(trace_incidents)}"
    )
    assert traces_by_id["INC-106"]["evidence_gaps"], "INC-106 must report explicit evidence_gaps"
    assert traces_by_id["INC-105"]["status"] != "REAL_INCIDENT", "INC-105 storm must not trigger mutation"
    assert traces_by_id["INC-106"]["status"] != "REAL_INCIDENT", "INC-106 conflict must hold safely"

    package_incidents: set[str] = set()
    for path in package_files:
        pkg = json.loads(path.read_text(encoding="utf-8"))
        assert pkg.get("mutations_applied") is False, (
            f"Expected mutations_applied to be False in {path}, got {pkg.get('mutations_applied')!r}"
        )
        assert pkg.get("gate_status") == "PENDING_APPROVAL", (
            f"Expected gate_status == 'PENDING_APPROVAL' in {path}, got {pkg.get('gate_status')!r}"
        )
        missing_fields = REQUIRED_PACKAGE_FIELDS - pkg.keys()
        assert not missing_fields, f"Missing Level 2 fields {sorted(missing_fields)} in {path}"
        assert isinstance(pkg["pre_checks"], list) and pkg["pre_checks"], (
            f"Expected non-empty pre_checks list in {path}"
        )
        package_incidents.add(pkg["incident_id"])

    assert package_incidents == real_incidents, (
        f"Approval packages {sorted(package_incidents)} do not match REAL_INCIDENT traces {sorted(real_incidents)}"
    )

    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    assert ledger.get("mode") == "OFFLINE_SIMULATED", f"Unexpected ledger mode: {ledger.get('mode')!r}"
    assert ledger.get("mutations_applied") is False, "Ledger mutations_applied must be False"
    entries = ledger.get("entries", [])
    assert {e["incident_id"] for e in entries} == EXPECTED_INCIDENTS, "Ledger missing expected incidents"
    for entry in entries:
        assert entry.get("mutations_applied") is False, f"Ledger entry mutated: {entry}"
        if entry["incident_id"] in real_incidents:
            assert entry.get("gate_status") == "PENDING_APPROVAL", f"Expected PENDING_APPROVAL for {entry}"
            assert entry.get("package_id") == f"APR-{entry['incident_id']}", f"Invalid package_id in {entry}"

    print(
        f"VERIFIED: {len(all_artifact_files)} artifact files clean (0 emails, 0 key=/secret= leaks); "
        f"{len(trace_files)} traces valid (confidence + evidence_gaps); "
        f"{len(package_files)} approval packages & ledger gated with mutations_applied=False."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
