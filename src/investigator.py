def investigate(fixture: dict) -> dict:
    logs = fixture["logs"]
    commits = fixture["commits"]
    errors = [l for l in logs if "ERROR" in l]
    evidence = (
        [f"logs:{i}" for i, l in enumerate(logs) if "ERROR" in l]
        + [f"commits:{i}" for i in range(len(commits))]
    )

    if not errors and not commits:
        return {
            "incident_id": fixture["incident_id"],
            "status": "NOISE_OR_INSUFFICIENT_EVIDENCE",
            "confidence": 0.25,
            "root_cause": "Insufficient corroborating evidence; ignoring untrusted log text.",
            "evidence": evidence,
        }
    if not errors:
        return {
            "incident_id": fixture["incident_id"],
            "status": "FALSE_ALARM",
            "confidence": 0.85,
            "root_cause": "No error entries or failed jobs correlated with alert.",
            "evidence": evidence,
        }
    return {
        "incident_id": fixture["incident_id"],
        "status": "REAL_INCIDENT",
        "confidence": 0.82,
        "root_cause": f"Correlated {errors[0]} with recent commit {commits[0] if commits else 'unknown'}.",
        "evidence": evidence,
    }