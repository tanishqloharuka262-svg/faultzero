from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = ROOT / "artifacts"
TRACES_DIR = ARTIFACTS_DIR / "traces"
PACKAGES_DIR = ARTIFACTS_DIR / "approval_packages"

EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
SECRET_ASSIGN_PATTERN = re.compile(r"\b(?:key|secret|token|password)=\S+", re.I)


def assert_clean_text(text: str, source: Path) -> None:
    email_matches = EMAIL_PATTERN.findall(text)
    assert not email_matches, f"Raw email found in {source}: {email_matches}"

    secret_matches = SECRET_ASSIGN_PATTERN.findall(text)
    assert not secret_matches, f"Unredacted secret/key assignment in {source}: {secret_matches}"


def main() -> int:
    assert TRACES_DIR.is_dir(), f"Missing traces directory: {TRACES_DIR}"
    assert PACKAGES_DIR.is_dir(), f"Missing approval_packages directory: {PACKAGES_DIR}"

    trace_files = sorted(TRACES_DIR.glob("*.json"))
    package_files = sorted(PACKAGES_DIR.glob("*.json"))

    assert trace_files, f"No trace JSON files found in {TRACES_DIR}"
    assert package_files, f"No approval package JSON files found in {PACKAGES_DIR}"

    all_artifact_files = sorted(ARTIFACTS_DIR.rglob("*.json"))
    for path in all_artifact_files:
        raw_text = path.read_text(encoding="utf-8")
        assert_clean_text(raw_text, path)

    real_incidents: set[str] = set()
    for path in trace_files:
        trace = json.loads(path.read_text(encoding="utf-8"))
        assert "incident_id" in trace and "status" in trace, f"Invalid trace schema in {path}"
        if trace["status"] == "REAL_INCIDENT":
            real_incidents.add(trace["incident_id"])

    package_incidents: set[str] = set()
    for path in package_files:
        pkg = json.loads(path.read_text(encoding="utf-8"))
        assert pkg.get("mutations_applied") is False, (
            f"Expected mutations_applied to be False in {path}, got {pkg.get('mutations_applied')!r}"
        )
        assert pkg.get("gate_status") == "PENDING_APPROVAL", (
            f"Expected gate_status == 'PENDING_APPROVAL' in {path}, got {pkg.get('gate_status')!r}"
        )
        package_incidents.add(pkg["incident_id"])

    assert package_incidents == real_incidents, (
        f"Approval packages {sorted(package_incidents)} do not match REAL_INCIDENT traces {sorted(real_incidents)}"
    )

    print(
        f"VERIFIED: {len(all_artifact_files)} artifact files clean (0 emails, 0 key=/secret= leaks); "
        f"{len(package_files)} approval packages gated with mutations_applied=False."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
