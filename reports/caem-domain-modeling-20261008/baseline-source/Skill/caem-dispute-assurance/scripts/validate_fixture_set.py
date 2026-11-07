#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "evals" / "fixtures.jsonl"

FORBIDDEN_KEYS = {
    "execute_refund",
    "mutate_atom",
    "legal_title_proven",
    "fraud_proven",
    "criminal_fraud",
}

def main():
    count = 0
    ids = set()
    for line_no, line in enumerate(FIXTURES.read_text().splitlines(), 1):
        if not line.strip():
            continue
        obj = json.loads(line)
        fid = obj.get("id")
        if not fid or fid in ids:
            raise SystemExit(f"invalid/duplicate fixture id at line {line_no}: {fid!r}")
        ids.add(fid)
        if "input" not in obj or "expected" not in obj:
            raise SystemExit(f"fixture missing input/expected at line {line_no}")
        count += 1
    if count < 20:
        raise SystemExit(f"expected at least 20 fixtures, got {count}")
    print(f"OK {count} fixtures")

if __name__ == "__main__":
    main()
