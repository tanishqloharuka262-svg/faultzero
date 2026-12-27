from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from reader import redact

ROOT = Path(__file__).resolve().parent.parent
PACKAGES_DIR = ROOT / "artifacts" / "approval_packages"
LEDGER_PATH = ROOT / "artifacts" / "approval_ledger.json"


def _resolve_package_path(identifier: str) -> Path:
    normalized = identifier.strip()
    if normalized.startswith("APR-"):
        normalized = normalized[4:]
    return PACKAGES_DIR / f"{normalized}.json"


def _print_package(pkg: dict) -> None:
    print(f"Package ID        : {pkg['package_id']}")
    print(f"Incident ID       : {pkg['incident_id']}")
    print(f"Gate Status       : {pkg['gate_status']}")
    print(f"Mutations Applied : {pkg['mutations_applied']}")
    print(f"Blast Radius      : {pkg['blast_radius']}")
    print("Pre-Checks        :")
    for item in pkg.get("pre_checks", []):
        print(f"  - {item}")
    print(f"Rollback Plan     : {pkg['rollback_plan']}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect a FaultZero pending approval package and record a dry-run human decision."
    )
    parser.add_argument("--list", action="store_true", help="List all pending approval packages.")
    parser.add_argument(
        "--incident",
        help="Incident or package ID to inspect (e.g., INC-102 or APR-INC-102).",
    )
    parser.add_argument(
        "--decision",
        choices=["APPROVE", "REJECT", "approve", "reject"],
        help="Simulated dry-run decision to record in artifacts/approval_ledger.json.",
    )
    parser.add_argument("--reviewer", help="Human reviewer identifier for audit trail.")
    parser.add_argument("--reason", help="Reason for the simulated approval/rejection.")

    args = parser.parse_args()

    if args.list:
        files = sorted(PACKAGES_DIR.glob("*.json"))
        if not files:
            print("No pending approval packages found.")
            return 0
        for path in files:
            pkg = json.loads(path.read_text(encoding="utf-8"))
            print(
                f"{pkg['package_id']} ({pkg['incident_id']}) -> {pkg['gate_status']} | "
                f"mutations_applied={pkg['mutations_applied']}"
            )
        return 0

    if not args.incident:
        parser.error("Provide --incident <INC-ID> or --list.")

    pkg_path = _resolve_package_path(args.incident)
    if not pkg_path.is_file():
        print(f"Error: approval package not found for {args.incident} ({pkg_path})", file=sys.stderr)
        return 1

    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    _print_package(pkg)

    if not args.decision:
        return 0

    if not args.reviewer or not args.reason:
        parser.error("--decision requires both --reviewer and --reason.")

    decision = args.decision.upper()
    if LEDGER_PATH.is_file():
        ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    else:
        ledger = {
            "ledger_version": "2.0",
            "mode": "OFFLINE_SIMULATED",
            "mutations_applied": False,
            "summary": {"total_incidents": 0, "pending_approval": 0, "held_no_mutation": 0},
            "entries": [],
        }

    dry_run_decisions = ledger.setdefault("dry_run_decisions", [])
    audit_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "incident_id": pkg["incident_id"],
        "package_id": pkg["package_id"],
        "decision": decision,
        "simulated_status": f"DRY_RUN_{decision}D" if decision == "APPROVE" else "DRY_RUN_REJECTED",
        "reviewer": redact(args.reviewer),
        "reason": redact(args.reason),
        "mutations_applied": False,
    }
    dry_run_decisions.append(audit_entry)
    ledger["mutations_applied"] = False

    LEDGER_PATH.write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    print(
        f"\nRecorded dry-run decision {decision} for {pkg['package_id']} in "
        "artifacts/approval_ledger.json (mutations_applied=False)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
