#!/usr/bin/env python3
from pathlib import Path
import json, sys
try:
    import jsonschema
except ImportError:
    jsonschema = None

ROOT = Path(__file__).resolve().parents[1]
fixture_path = ROOT / "evals" / "fixtures.jsonl"
schema_path = ROOT / "assets" / "schemas" / "eval-fixture.schema.json"
schema = json.loads(schema_path.read_text())
errors=[]
seen=set()
count=0
for n,line in enumerate(fixture_path.read_text().splitlines(),1):
    if not line.strip(): continue
    count += 1
    try: obj=json.loads(line)
    except Exception as e:
        errors.append(f"line {n}: invalid JSON: {e}")
        continue
    if obj.get('id') in seen: errors.append(f"line {n}: duplicate id {obj.get('id')}")
    seen.add(obj.get('id'))
    if jsonschema:
        try: jsonschema.validate(obj,schema)
        except Exception as e: errors.append(f"line {n}: schema: {e.message if hasattr(e,'message') else e}")
    else:
        for key in schema['required']:
            if key not in obj: errors.append(f"line {n}: missing {key}")
if not 80 <= count <= 120: errors.append(f"fixture count {count} outside 80-120")
if errors:
    print("FAIL")
    print("\n".join(errors))
    sys.exit(1)
print(f"PASS: {count} fixtures; jsonschema={'enabled' if jsonschema else 'fallback structural checks'}")
