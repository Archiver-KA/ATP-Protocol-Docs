from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
SCHEMAS=ROOT/'assets'/'schemas'
expected={'negotiation-planner-request.schema.json','negotiation-option.schema.json','negotiation-planner-package.schema.json'}
for name in expected:
    p=SCHEMAS/name
    assert p.exists(), f'missing {name}'
    json.loads(p.read_text())
rows=[json.loads(x) for x in (ROOT/'evals'/'fixtures.jsonl').read_text().splitlines() if x.strip()]
assert len(rows)==20
assert len({r['id'] for r in rows})==20
assert all(r.get('expect') and r.get('mustNot') for r in rows)
pkg=json.loads((SCHEMAS/'negotiation-planner-package.schema.json').read_text())
pp=pkg['properties']['prohibitedEffects']
assert pp['minItems']==14 and pp['maxItems']==14 and len(pp['allOf'])==14
opt=json.loads((SCHEMAS/'negotiation-option.schema.json').read_text())
assert opt['properties']['sendAuthority']['const']=='NONE'
assert opt['properties']['commitmentAuthority']['const']=='NONE'
print('OK 3 schemas; 20 fixtures; 14 prohibited effects')
