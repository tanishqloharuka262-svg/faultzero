import json
from pathlib import Path
from reader import load_fixture
from investigator import investigate
from approval import build_approval_package

ROOT = Path(__file__).resolve().parent.parent
traces_dir = ROOT / "artifacts" / "traces"
pkg_dir = ROOT / "artifacts" / "approval_packages"
traces_dir.mkdir(parents=True, exist_ok=True)
pkg_dir.mkdir(parents=True, exist_ok=True)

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
    print(fx["incident_id"], "->", diag["status"], "| approval:", "YES" if pkg else "NO")
