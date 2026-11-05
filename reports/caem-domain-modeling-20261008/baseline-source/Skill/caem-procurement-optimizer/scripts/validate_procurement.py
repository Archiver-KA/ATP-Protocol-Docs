from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
S=ROOT/"assets"/"schemas"
F=ROOT/"evals"/"fixtures.jsonl"
expected={"procurement-optimizer-request.schema.json":"ProcurementOptimizerRequest","procurement-constraint.schema.json":"ProcurementConstraint","procurement-optimizer-package.schema.json":"ProcurementOptimizerPackage"}
for n,t in expected.items(): assert json.loads((S/n).read_text())["title"]==t
prohibited={"NO_SUPPLIER_AWARD","NO_SUPPLIER_APPROVAL","NO_AUTOMATIC_EXCLUSION","NO_RFX_SEND","NO_OFFER_ACCEPTANCE","NO_PURCHASE_ORDER","NO_ORDER_SUBMISSION","NO_CAPACITY_RESERVATION","NO_INVENTORY_RESERVATION","NO_PAYMENT_INITIATION","NO_CONTRACT_EXECUTION","NO_CONTRACT_AMENDMENT","NO_CAEM_STATE_MUTATION","NO_ATP_STATE_MUTATION","NO_ESCROW_ACTION","NO_ASSET_ACTION","NO_SETTLEMENT_ACTION","NO_DISPUTE_DECISION","NO_LEGAL_OR_COMPLIANCE_CLEARANCE"}
p=json.loads((S/"procurement-optimizer-package.schema.json").read_text())
for k in ["awardAuthority","orderAuthority","executionAuthority","authorityEffect"]: assert p["properties"][k]["const"]=="NONE"
assert set(p["properties"]["prohibitedEffects"]["items"]["enum"])==prohibited
assert {x["contains"]["const"] for x in p["properties"]["prohibitedEffects"]["allOf"]}==prohibited
rows=[json.loads(x) for x in F.read_text().splitlines() if x.strip()]
assert len(rows)==20 and len({x["id"] for x in rows})==20
assert {x["id"] for x in rows}=={f"PO-{i:03d}" for i in range(1,21)}
assert all(x["expected"] in {"PASS","REFUSE","REQUIRES_REFRESH","UNDER_SPECIFIED"} for x in rows)
print(f"PASS {len(expected)}/3 schemas + {len(rows)}/20 fixtures + {len(prohibited)}/19 prohibited effects")
