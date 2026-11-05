#!/usr/bin/env python3
import json
import sys
from pathlib import Path

try:
    import jsonschema
except ImportError:
    print("jsonschema is required", file=sys.stderr)
    sys.exit(2)

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "assets" / "schemas"

SCHEMA_MAP = {
    "claim": "claim.schema.json",
    "evidence": "evidence-item.schema.json",
    "finding": "finding.schema.json",
    "package": "resolution-evidence-package.schema.json",
}

def main():
    if len(sys.argv) != 3 or sys.argv[1] not in SCHEMA_MAP:
        print("usage: validate_assurance_ir.py <claim|evidence|finding|package> <json-file>", file=sys.stderr)
        return 2

    schema = json.loads((SCHEMAS / SCHEMA_MAP[sys.argv[1]]).read_text())
    data = json.loads(Path(sys.argv[2]).read_text())
    jsonschema.validate(data, schema)
    print("OK")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
