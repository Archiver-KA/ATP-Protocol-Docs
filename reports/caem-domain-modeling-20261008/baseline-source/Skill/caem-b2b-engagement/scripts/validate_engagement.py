from pathlib import Path
import json
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parents[1]
SCHEMAS=ROOT/'assets'/'schemas'
EVALS=ROOT/'evals'/'fixtures.jsonl'
files=sorted(SCHEMAS.glob('*.json'))
assert len(files)==3, f'expected 3 schemas, got {len(files)}'
for p in files:
    s=json.loads(p.read_text())
    Draft202012Validator.check_schema(s)
fixtures=[json.loads(x) for x in EVALS.read_text().splitlines() if x.strip()]
assert len(fixtures)==20, f'expected 20 fixtures, got {len(fixtures)}'
ids=[x['id'] for x in fixtures]
assert len(ids)==len(set(ids)), 'duplicate fixture ids'
package=json.loads((SCHEMAS/'b2b-engagement-package.schema.json').read_text())
props=package['properties']
for k in ['sendAuthority','representationAuthority','commitmentAuthority','acceptanceAuthority','stateMutationAuthority','authorityEffect']:
    assert props[k]['const']=='NONE'
pe=props['prohibitedEffects']
assert len(pe['items']['enum'])==28, len(pe['items']['enum'])
assert len(pe['allOf'])==28
artifact=json.loads((SCHEMAS/'engagement-artifact.schema.json').read_text())
for k in ['sendAuthority','representationAuthority','commitmentAuthority','acceptanceAuthority','authorityEffect']:
    assert artifact['properties'][k]['const']=='NONE'
assert artifact['properties']['requiresApproval']['const'] is True
print('OK schemas=3 fixtures=20 prohibitedEffects=28 artifactAuthorityGuards=5')
