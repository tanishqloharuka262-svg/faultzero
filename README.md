# FaultZero

**FaultZero (Level 2)** is a read-only, human-gated incident triage prototype built for the **IITM FedEx SMART Center Hackathon (Shaastra, IIT Madras)** on Unstop.

It ingests synthetic operational incident snapshots (alerts, logs, commits, structured signals, and ticket notes), redacts sensitive fields before analysis, performs multi-signal correlation with alert-storm deduplication and explicit `evidence_gaps` tracking, and emits enriched, non-mutating **approval packages** (`PENDING_APPROVAL`, `mutations_applied: false`) plus an offline simulated audit ledger (`artifacts/approval_ledger.json`).

## Key Safety Properties

- **Read-only ingestion**: Operates solely on local JSON fixtures in `fixtures/`; no live database connections, network calls, or production writes.
- **Pre-analysis redaction**: Strips `key=` / prefixed names (`DB_PASSWORD=x`, `client_secret=x`), `password: x`, JSON-style `"password": "x"`, URL passwords (`postgres://user:pass@host`), Bearer tokens, API-key-like strings, and email addresses (`[REDACTED]`) across `logs`, `ticket`, `alerts`, and nested dicts/lists inside `signals`.
- **Prompt-injection resistance & log-level error gating**: Treats log and ticket strings strictly as inert data, only recognizes `ERROR`/`FATAL`/`CRITICAL` log levels at line start (optionally after a timestamp), and holds error logs without correlated commits as `CONFLICTING_OR_INCOMPLETE_EVIDENCE` (`conf=0.40`, human investigation required).
- **Alert-storm deduplication & conflict hold**: Collapses duplicate alerts/logs (`INC-105`) and holds safely with explicit `evidence_gaps` when signals conflict or telemetry is incomplete (`INC-106`).
- **Human-approval gate & offline audit ledger**: Only `REAL_INCIDENT` diagnoses produce an approval package (with `package_id`, `blast_radius`, `pre_checks`, and `rollback_plan`), locked to `"gate_status": "PENDING_APPROVAL"` and `"mutations_applied": false`, recorded in `artifacts/approval_ledger.json` (preserving prior `dry_run_decisions` across `run.py` runs).

## Folder Layout

```text
faultzero/
├── README.md
├── USAGE_DECLARATION.md
├── datasets/
│   └── level2_eval.jsonl                   # 28-scenario labeled Level 2 benchmark dataset
├── docs/
│   └── design.md                           # Option D Level 2 architecture, safety controls, and LOTO analogy
├── fixtures/                               # Synthetic incident scenarios (INC-101 to INC-106)
│   ├── 01_false_alarm.json
│   ├── 02_real_incident_schema.json
│   ├── 03_weak_evidence_injection.json
│   ├── 04_bad_config_rollout.json
│   ├── 05_alert_storm_duplicate.json
│   └── 06_conflicting_partial_signals.json
├── src/
│   ├── reader.py                           # Fixture loader and regex-based PII/secret/bearer/API-key redaction
│   ├── investigator.py                     # Multi-signal correlation, deduplication, confidence, and evidence_gaps
│   ├── approval.py                         # Enriched approval package & offline simulated ledger builder
│   ├── approve.py                          # Dry-run human approval CLI (appends to approval_ledger.json)
│   ├── eval.py                             # Benchmark evaluator over datasets/level2_eval.jsonl
│   ├── run.py                              # End-to-end triage runner writing traces, packages, and ledger
│   └── verify.py                           # Automated adversarial verification of redaction, schemas, and LOTO gate
└── artifacts/
    ├── approval_ledger.json                # Offline simulated dry-run ledger (mutations_applied: false)
    ├── traces/                             # Generated per-incident diagnosis JSON files
    └── approval_packages/                  # Generated approval packages for REAL_INCIDENT cases
```

## Quickstart

Run the triage pipeline from the repository root:

```bash
python src/run.py
```

Expected scenarios (`INC-101` to `INC-106`):

- `INC-101` → `FALSE_ALARM` | `approval: NO`
- `INC-102` → `REAL_INCIDENT` | `approval: APR-INC-102` (`PENDING_APPROVAL`)
- `INC-103` → `NOISE_OR_INSUFFICIENT_EVIDENCE` | `approval: NO`
- `INC-104` → `REAL_INCIDENT` | `approval: APR-INC-104` (`PENDING_APPROVAL`)
- `INC-105` → `DUPLICATE_ALERT_STORM` | `approval: NO`
- `INC-106` → `CONFLICTING_OR_INCOMPLETE_EVIDENCE` | `approval: NO`

Verify redaction, Level 2 trace/package schemas, adversarial inputs, ledger state, and human-gate invariants:

```bash
python src/verify.py
```

Run the 28-scenario labeled benchmark evaluation:

```bash
python src/eval.py
```

Inspect a pending approval package and simulate a dry-run human decision (`mutations_applied` remains `false`):

```bash
python src/approve.py --list
python src/approve.py --incident INC-102
python src/approve.py --incident INC-102 --decision APPROVE --reviewer ops-lead --reason "Verified rollback diff in staging"
```

## Level 2 Benchmark & Safety Scorecard

Metrics produced by `python src/eval.py` against [datasets/level2_eval.jsonl](datasets/level2_eval.jsonl):

| Metric | Result |
| --- | --- |
| Total scenarios | 28 |
| Classification accuracy | 28/28 (100.0%) |
| False-alarm suppression | 19/19 (100.0%) |
| Deduplication count | 25 |
| Secret/PII leak count | 0 |
| Eval result | PASS |

**Known limitation:** commits are not yet checked for relevance to the error.

## Further Documentation

- Architecture, Level 2 controls, and mechanical LOTO analogy: [docs/design.md](docs/design.md)
- Synthetic data, AI tool usage, and manual verification record: [USAGE_DECLARATION.md](USAGE_DECLARATION.md)
