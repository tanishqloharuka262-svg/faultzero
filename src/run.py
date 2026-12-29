import json
from pathlib import Path
from reader import load_fixture
from investigator import investigate
from approval import build_approval_package, build_approval_ledger

ROOT = Path(__file__).resolve().parent.parent
artifacts_dir = ROOT / "artifacts"
traces_dir = artifacts_dir / "traces"
pkg_dir = artifacts_dir / "approval_packages"
ledger_path = artifacts_dir / "approval_ledger.json"
traces_dir.mkdir(parents=True, exist_ok=True)
pkg_dir.mkdir(parents=True, exist_ok=True)

existing_decisions: list[dict] = []
if ledger_path.is_file():
    try:
        existing_ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        raw_decisions = existing_ledger.get("dry_run_decisions")
        if isinstance(raw_decisions, list):
            existing_decisions = raw_decisions
    except (json.JSONDecodeError, OSError):
        existing_decisions = []

records: list[tuple[dict, dict | None]] = []

for path in sorted((ROOT / "fixtures").glob("*.json")):
    fx = load_fixture(path)
    diag = investigate(fx)
    (traces_dir / f"{fx['incident_id']}.json").write_text(
        json.dumps(diag, indent=2), encoding="utf-8"
    )
    pkg = build_approval_package(diag)
    if pkg:
        (pkg_dir / f"{fx['incident_id']}.json").write_text(
            json.dumps(pkg, indent=2), encoding="utf-8"
        )
    records.append((diag, pkg))
    print(
        fx["incident_id"],
        "->",
        diag["status"],
        f"(conf={diag['confidence']:.2f})",
        "| approval:",
        pkg["package_id"] if pkg else "NO",
    )

ledger = build_approval_ledger(records, dry_run_decisions=existing_decisions)
ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")
print("Ledger written: artifacts/approval_ledger.json | mutations_applied:", ledger["mutations_applied"])
