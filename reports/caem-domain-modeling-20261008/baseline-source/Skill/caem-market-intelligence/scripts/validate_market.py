#!/usr/bin/env python3
import json, pathlib, sys
root=pathlib.Path(__file__).resolve().parents[1]
errors=[]
for p in (root/'assets'/'schemas').glob('*.json'):
    try: json.loads(p.read_text())
    except Exception as e: errors.append(f"{p.name}: {e}")
for i,line in enumerate((root/'evals'/'fixtures.jsonl').read_text().splitlines(),1):
    try: json.loads(line)
    except Exception as e: errors.append(f"fixture {i}: {e}")
if errors:
    print('FAIL'); print('\n'.join(errors)); sys.exit(1)
print('PASS market schemas + fixtures')
