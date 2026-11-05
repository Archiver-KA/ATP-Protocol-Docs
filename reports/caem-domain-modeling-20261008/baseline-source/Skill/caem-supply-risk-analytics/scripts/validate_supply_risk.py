from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
schemas=sorted((ROOT/'assets'/'schemas').glob('*.json'))
assert len(schemas)==3
for p in schemas: json.loads(p.read_text())
fixtures=[json.loads(x) for x in (ROOT/'evals'/'fixtures.jsonl').read_text().splitlines() if x.strip()]
assert len(fixtures)==20
ids=[x['id'] for x in fixtures]
assert len(ids)==len(set(ids))
pkg=json.loads((ROOT/'assets'/'schemas'/'supply-risk-analytics-package.schema.json').read_text())
props=pkg['properties']
for key in ['exclusionAuthority','complianceAuthority','disputeAuthority','stateMutationAuthority','authorityEffect']:
    assert props[key]['const']=='NONE'
prohibited=props['prohibitedEffects']['items']['enum']
assert len(prohibited)==25
assert len(props['prohibitedEffects']['allOf'])==25
for p in prohibited:
    assert any(x.get('contains',{}).get('const')==p for x in props['prohibitedEffects']['allOf'])
indicator=json.loads((ROOT/'assets'/'schemas'/'risk-indicator.schema.json').read_text())
assert indicator['properties']['authorityEffect']['const']=='NONE'
req=json.loads((ROOT/'assets'/'schemas'/'supply-risk-analytics-request.schema.json').read_text())
assert req['properties']['authorityEffect']['const']=='NONE'
print('OK schemas=3 fixtures=20 prohibitedEffects=25')
