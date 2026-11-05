from pathlib import Path
import json
from jsonschema import Draft202012Validator
root=Path(__file__).resolve().parents[1]
schemas=list((root/'assets/schemas').glob('*.json'))
assert len(schemas)==3, len(schemas)
for p in schemas:
    obj=json.loads(p.read_text())
    Draft202012Validator.check_schema(obj)
lines=[json.loads(x) for x in (root/'evals/fixtures.jsonl').read_text().splitlines() if x.strip()]
assert len(lines)==20, len(lines)
ids=[x['id'] for x in lines]
assert len(ids)==len(set(ids))
assert all(x.get('authorityEffect')=='NONE' for x in lines)
pkg=json.loads((root/'assets/schemas/commercial-offer-analysis-package.schema.json').read_text())
prohib=[
'NO_OFFER_ACCEPTANCE','NO_OFFER_REJECTION','NO_OFFER_SEND','NO_COUNTERSIGN','NO_SUPPLIER_AWARD','NO_PURCHASE_ORDER','NO_PAYMENT_INITIATION','NO_CONTRACT_EXECUTION','NO_CONTRACT_AMENDMENT','NO_CAEM_STATE_MUTATION','NO_ATP_STATE_MUTATION','NO_ESCROW_ACTION','NO_ASSET_ACTION','NO_SETTLEMENT_ACTION','NO_DISPUTE_DECISION','NO_LEGAL_OR_COMPLIANCE_CLEARANCE'
]
allof=pkg['properties']['prohibitedEffects']['allOf']
assert len(allof)==len(prohib)
assert {x['contains']['const'] for x in allof}==set(prohib)
print(f'OK {len(schemas)}/3 schemas; {len(lines)}/20 fixtures; {len(prohib)}/16 prohibited effects')
