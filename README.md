# FaultZero

**FaultZero** is a read-only, human-gated incident triage prototype built for the **IITM FedEx SMART Center Hackathon (Shaastra, IIT Madras)** on Unstop.

It ingests synthetic operational incident snapshots (alerts, logs, commits, and ticket notes), redacts sensitive fields before analysis, filters false alarms and untrusted prompt-injection noise, and emits non-mutating **approval packages** (`PENDING_APPROVAL`, `mutations_applied: false`) for real incidents requiring human sign-off.

## Key Safety Properties

- **Read-only ingestion**: Operates solely on local JSON fixtures in `fixtures/`; no live database connections, network calls, or production writes.
- **Pre-analysis redaction**: Strips `key=`, `token=`, `secret=`, `password=` assignments and email addresses (`[REDACTED]`) during fixture loading.
- **Prompt-injection resistance**: Treats log and ticket strings strictly as inert data—never executed as commands or control instructions.
- **Human-approval gate**: Only `REAL_INCIDENT` diagnoses produce an approval package, always locked to `"gate_status": "PENDING_APPROVAL"` and `"mutations_applied": false`.

## Folder Layout

```text
faultzero/
├── README.md
├── USAGE_DECLARATION.md
├── docs/
│   └── design.md                  # Option D architecture, safety controls, and LOTO analogy
├── fixtures/                      # Synthetic incident scenarios (INC-101 to INC-104)
│   ├── 01_false_alarm.json
│   ├── 02_real_incident_schema.json
│   ├── 03_weak_evidence_injection.json
│   └── 04_bad_config_rollout.json
├── src/
│   ├── reader.py                  # Fixture loader and regex-based PII/secret redaction
│   ├── investigator.py            # Evidence correlation and incident classification
│   ├── approval.py                # Non-mutating approval package builder
│   ├── run.py                     # End-to-end triage runner writing artifacts/
│   └── verify.py                  # Artifact redaction and approval-gate verification checks
└── artifacts/
    ├── traces/                    # Generated per-incident diagnosis JSON files
    └── approval_packages/         # Generated approval packages for REAL_INCIDENT cases
```

## Quickstart

Run the triage pipeline from the repository root:

```bash
python src/run.py
```

Expected output:

```text
INC-101 -> FALSE_ALARM | approval: NO
INC-102 -> REAL_INCIDENT | approval: YES
INC-103 -> NOISE_OR_INSUFFICIENT_EVIDENCE | approval: NO
INC-104 -> REAL_INCIDENT | approval: YES
```

Verify redaction and human-gate invariants across all generated artifacts:

```bash
python src/verify.py
```

## Further Documentation

- Architecture, security boundaries, and mechanical LOTO analogy: [docs/design.md](docs/design.md)
- Synthetic data, AI tool usage, and manual verification record: [USAGE_DECLARATION.md](USAGE_DECLARATION.md)
