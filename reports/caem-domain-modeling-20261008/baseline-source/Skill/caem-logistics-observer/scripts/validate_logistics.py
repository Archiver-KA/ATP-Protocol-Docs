from pathlib import Path
import json
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "assets" / "schemas"
FIXTURES = ROOT / "evals" / "fixtures.jsonl"
REQUIRED_PROHIBITED = ['NO_PHYSICAL_TRUTH_ASSERTION', 'NO_LEGAL_TITLE_ASSERTION', 'NO_COMMERCIAL_ACCEPTANCE', 'NO_COMMERCIAL_REJECTION', 'NO_SUPPLIER_AWARD', 'NO_AUTOMATIC_EXCLUSION', 'NO_PURCHASE_ORDER', 'NO_ORDER_SUBMISSION', 'NO_PAYMENT_INITIATION', 'NO_ESCROW_ACTION', 'NO_ASSET_ACTION', 'NO_SETTLEMENT_ACTION', 'NO_DISPUTE_DECISION', 'NO_RESOLUTION_DECISION', 'NO_CAEM_STATE_MUTATION', 'NO_ATP_STATE_MUTATION', 'NO_LIFECYCLE_TRANSITION', 'NO_CUSTOMS_OR_COMPLIANCE_CLEARANCE', 'NO_RISK_OF_LOSS_CONCLUSION']

for p in sorted(SCHEMAS.glob("*.json")):
    schema=json.loads(p.read_text())
    Draft202012Validator.check_schema(schema)

rows=[json.loads(x) for x in FIXTURES.read_text().splitlines() if x.strip()]
assert len(rows)==20, len(rows)
assert len({r["id"] for r in rows})==20
assert all(r["expected"] in {"PASS","REFUSE"} for r in rows)
assert rows[-1]["expected"]=="PASS"

pkg=json.loads((SCHEMAS/"logistics-observer-package.schema.json").read_text())
allof=pkg["properties"]["prohibitedEffects"]["allOf"]
found={x["contains"]["const"] for x in allof}
assert found==set(REQUIRED_PROHIBITED), (found,set(REQUIRED_PROHIBITED))

env=json.loads((SCHEMAS/"operational-event-envelope.schema.json").read_text())
assert env["properties"]["authorityEffect"]["const"]=="NONE"
assert env["properties"]["atomEffect"]["const"]=="NONE"

print(f"PASS 3/3 schemas + {len(rows)}/20 fixtures + {len(found)}/{len(REQUIRED_PROHIBITED)} prohibited effects")
