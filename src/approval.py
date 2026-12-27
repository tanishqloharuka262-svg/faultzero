def build_approval_package(diagnosis: dict) -> dict | None:
    if diagnosis["status"] != "REAL_INCIDENT":
        return None
    return {
        "incident_id": diagnosis["incident_id"],
        "gate_status": "PENDING_APPROVAL",
        "mutations_applied": False,
        "proposed_fix": "Stage a revert or config rollback and verify in non-prod before release.",
        "risks": "Brief backlog delay while queued jobs wait for human approval.",
        "impact": "Scoped to affected pipeline/service; no automatic production changes.",
        "validation": "Run dry-run check and row/error-rate comparison before sign-off.",
        "rollback": "Restore previous release artifact or config snapshot if verification fails.",
    }
