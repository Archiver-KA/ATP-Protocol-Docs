from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
files=list((ROOT/'assets'/'schemas').glob('*.json'))
for p in files: json.loads(p.read_text())
rows=[json.loads(x) for x in (ROOT/'evals'/'fixtures.jsonl').read_text().splitlines() if x.strip()]
assert len(files)==3, len(files)
assert len(rows)==20, len(rows)
assert len({r['id'] for r in rows})==20
assert all(r['authorityEffect']=='NONE' for r in rows)
assert all(r['expected'] for r in rows)
print(f'OK schemas={len(files)} fixtures={len(rows)}')
