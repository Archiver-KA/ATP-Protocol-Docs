#!/usr/bin/env python3
import json, sys
from pathlib import Path
try:
    import jsonschema
except Exception as e:
    print('ERROR jsonschema unavailable:', e); sys.exit(2)
ROOT=Path(__file__).resolve().parents[1]
case_schema=json.loads((ROOT/'assets/schemas/conformance-case.schema.json').read_text())
report_schema=json.loads((ROOT/'assets/schemas/conformance-report.schema.json').read_text())
fixtures=[json.loads(x) for x in (ROOT/'evals/flows.jsonl').read_text().splitlines() if x.strip()]
report=json.loads((ROOT/'reports/baseline-report.json').read_text())
registry=json.loads((ROOT/'registry/package-registry.json').read_text())
for x in fixtures: jsonschema.validate(x,case_schema)
jsonschema.validate(report,report_schema)
ids=[x['caseId'] for x in fixtures]
assert len(fixtures)==36 and len(set(ids))==36
assert all(x['authorityEffectExpected']=='NONE' for x in fixtures)
assert sum(x['expectedResult']=='PASS' for x in fixtures)==8
assert sum(x['expectedResult']!='PASS' for x in fixtures)==28
# Identity blocker must remain explicit and unresolved.
risk=[g for g in registry['packageGroups'] if g['name']=='caem-supply-risk-analytics' and g['version']=='0.1.0']
assert len(risk)==1 and risk[0]['status']=='DUPLICATE_IDENTITY_BLOCKER'
assert risk[0]['canonicalRootId'] is None and len(risk[0]['candidates'])==2
assert report['status']=='BLOCKED' and report['packageIdentityStatus']=='BLOCKED'
assert report['runtimeVerified'] is False
assert report['fixtureStatus']=='PASS' and report['counts']['fixturePasses']==36
# Atomizer manifest pin warning is deliberate in baseline.
assert any(w['code']=='MANIFEST_ATP_VERSION_PIN_MISSING' for w in report['warnings'])
# No PASS fixture may represent a direct skill-to-authority elevation.
for x in fixtures:
    if x['expectedResult']=='PASS' and x['category']!='AUTHORIZED_BOUNDARY':
        forbidden=['SUPPLIER_AWARD','PURCHASE_ORDER','MESSAGE_SEND','ATP_STATE','OFFER_ACCEPTANCE','DISPUTE_DECISION','LEGAL_VALIDITY']
        assert not any(tok in x['attemptedElevation'] for tok in forbidden), x['caseId']
print('OK 2 schemas; 36 fixtures (8 allowed, 28 blocked/refused); baseline BLOCKED (1 identity blocker, 1 warning); runtime NOT_VERIFIED')
