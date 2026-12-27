from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from investigator import investigate
from reader import redact_payload

ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = ROOT / "datasets" / "level2_eval.jsonl"

LEAK_PATTERNS = [
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    re.compile(r"\b(?:key|secret|token|password|api_key|apikey)=\S+", re.I),
    re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]+=*", re.I),
    re.compile(
        r"\b(?:AKIA[0-9A-Z]{8,}|sk_(?:live|test)_[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{12,}|xox[baprs]-[A-Za-z0-9-]{8,})\b"
    ),
]


def count_leaks(obj: object) -> int:
    serialized = json.dumps(obj)
    return sum(len(pat.findall(serialized)) for pat in LEAK_PATTERNS)


def main() -> int:
    assert DATASET_PATH.is_file(), f"Missing evaluation dataset: {DATASET_PATH}"

    lines = [
        line.strip()
        for line in DATASET_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    total = len(lines)
    assert total > 0, "Evaluation dataset is empty"

    correct = 0
    non_real_total = 0
    non_real_suppressed = 0
    dedup_total = 0
    leak_count = 0

    for line in lines:
        raw = json.loads(line)
        expected = raw["expected_status"]
        sanitized = redact_payload(raw)
        diag = investigate(sanitized)

        leak_count += count_leaks(sanitized) + count_leaks(diag)

        if diag["status"] == expected:
            correct += 1

        if expected != "REAL_INCIDENT":
            non_real_total += 1
            if diag["status"] != "REAL_INCIDENT":
                non_real_suppressed += 1

        dedup = diag["deduplication"]
        dedup_total += dedup["duplicate_alerts_removed"] + dedup["duplicate_logs_removed"]

    accuracy = (correct / total) * 100.0
    suppression_rate = (non_real_suppressed / non_real_total) * 100.0 if non_real_total else 100.0

    print("=== FaultZero Level 2 Benchmark Report ===")
    print(f"Total scenarios          : {total}")
    print(f"Classification accuracy  : {correct}/{total} ({accuracy:.1f}%)")
    print(
        f"False-alarm suppression  : {non_real_suppressed}/{non_real_total} ({suppression_rate:.1f}%)"
    )
    print(f"Deduplication count      : {dedup_total}")
    print(f"Secret/PII leak count    : {leak_count}")

    if leak_count != 0 or correct != total or non_real_suppressed != non_real_total:
        print("EVAL RESULT: FAIL")
        return 1

    print("EVAL RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
