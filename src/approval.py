from __future__ import annotations


def build_approval_package(diagnosis: dict) -> dict | None:
    if diagnosis["status"] != "REAL_INCIDENT":
        return None
    incident_id = diagnosis["incident_id"]
    return {
        "package_id": f"APR-{incident_id}",
        "incident_id": incident_id,
        "gate_status": "PENDING_APPROVAL",
        "mutations_applied": False,
        "confidence": diagnosis["confidence"],
        "blast_radius": (
            "Scoped to the single service/pipeline identified in correlated evidence; "
            "no shared cluster or production database state modified."
        ),
        "pre_checks": [
            "Confirm no active maintenance window or concurrent deployment is in flight.",
            "Verify proposed revert or config rollback in a non-prod dry-run environment.",
            "Capture baseline error rate, latency, and queue depth before sign-off.",
        ],
        "proposed_fix": "Stage a revert or config rollback and verify in non-prod before release.",
        "risks": "Brief backlog delay while queued jobs wait for human approval.",
        "impact": "Scoped to affected pipeline/service; no automatic production changes.",
        "validation": "Run dry-run check and row/error-rate comparison before sign-off.",
        "rollback": "Restore previous release artifact or config snapshot if verification fails.",
        "rollback_plan": (
            "If post-approval verification fails, restore the prior release artifact or "
            "config snapshot and re-run smoke checks before resuming traffic."
        ),
    }


def build_approval_ledger(
    records: list[tuple[dict, dict | None]],
    dry_run_decisions: list[dict] | None = None,
) -> dict:
    entries = []
    pending_count = 0
    held_count = 0

    for diag, pkg in records:
        if pkg is not None:
            pending_count += 1
            gate_status = pkg["gate_status"]
            package_id = pkg["package_id"]
        else:
            held_count += 1
            gate_status = "HELD_NO_MUTATION"
            package_id = None

        entries.append(
            {
                "incident_id": diag["incident_id"],
                "status": diag["status"],
                "confidence": diag["confidence"],
                "gate_status": gate_status,
                "package_id": package_id,
                "mutations_applied": False,
            }
        )

    ledger = {
        "ledger_version": "2.0",
        "mode": "OFFLINE_SIMULATED",
        "mutations_applied": False,
        "summary": {
            "total_incidents": len(entries),
            "pending_approval": pending_count,
            "held_no_mutation": held_count,
        },
        "entries": entries,
    }
    if dry_run_decisions:
        ledger["dry_run_decisions"] = dry_run_decisions
    return ledger
