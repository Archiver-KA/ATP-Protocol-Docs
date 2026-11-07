from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "assets" / "schemas"
FIXTURES = ROOT / "evals" / "fixtures.jsonl"
SKILL = ROOT / "SKILL.md"
REFERENCES = [
    ROOT / "references" / "01_form_contract_and_ui_mapping.md",
    ROOT / "references" / "02_domain_profiles_service_supply_otc.md",
    ROOT / "references" / "03_policy_binding_and_approval_matrix.md",
    ROOT / "references" / "04_lifecycle_validation_and_evidence.md",
    ROOT / "references" / "05_domain_form_plan_templates.md",
    ROOT / "references" / "06_freelance_form_and_policy.md",
]

EXPECTED_SCHEMAS = {
    "form-field.schema.json": "FormField",
    "form-policy.schema.json": "FormPolicy",
    "form-plan-request.schema.json": "FormPlanRequest",
    "form-plan-package.schema.json": "FormPlanPackage",
}

for name, title in EXPECTED_SCHEMAS.items():
    schema = json.loads((SCHEMAS / name).read_text(encoding="utf-8"))
    assert schema["title"] == title, (name, schema.get("title"))

assert SKILL.exists()
skill_text = SKILL.read_text(encoding="utf-8")
for reference in REFERENCES:
    assert reference.exists(), reference
    assert reference.name in skill_text, reference.name

package = json.loads((SCHEMAS / "form-plan-package.schema.json").read_text(encoding="utf-8"))
required_domains = {
    "PRODUCT_CATALOG",
    "SERVICE_OFFER",
    "FREELANCE_OFFER",
    "SUPPLY_REQUEST",
    "OTC_PRODUCT",
    "ORDER_TO_CASH",
    "CUSTOM",
}
assert required_domains <= set(package["properties"]["domain"]["enum"])
for schema_name in ["form-policy.schema.json", "form-plan-request.schema.json"]:
    schema = json.loads((SCHEMAS / schema_name).read_text(encoding="utf-8"))
    assert required_domains <= set(schema["properties"]["domain"]["enum"]), schema_name
assert package["properties"]["planState"]["const"] == "CANDIDATE"
assert package["properties"]["approvalState"]["const"] == "UNAPPROVED"
assert package["properties"]["authorityEffect"]["const"] == "NONE"
for key in [
    "commitmentAuthority",
    "pricingAuthority",
    "inventoryAuthority",
    "supplierAwardAuthority",
    "orderAuthority",
    "publicationAuthority",
    "medicalClaimAuthority",
    "paymentAuthority",
    "stateMutationAuthority",
]:
    assert package["properties"][key]["const"] == "NONE", key

required_prohibited = {
    "NO_AUTOMATIC_PUBLICATION",
    "NO_SERVICE_BOOKING",
    "NO_FREELANCE_MATCH_ACCEPTANCE",
    "NO_FREELANCE_ASSIGNMENT",
    "NO_IDENTITY_VERIFICATION",
    "NO_WORKER_CLASSIFICATION",
    "NO_PORTFOLIO_OWNERSHIP_DETERMINATION",
    "NO_CAPACITY_RESERVATION",
    "NO_RATE_AUTHORIZATION",
    "NO_SLA_COMMITMENT",
    "NO_SUPPLIER_AWARD",
    "NO_PURCHASE_ORDER",
    "NO_INVENTORY_RESERVATION",
    "NO_PRICE_AUTHORIZATION",
    "NO_TAX_DETERMINATION",
    "NO_OTC_REGULATORY_CLEARANCE",
    "NO_MEDICAL_ADVICE",
    "NO_ORDER_ACCEPTANCE",
    "NO_INVOICE_POSTING",
    "NO_PAYMENT_INITIATION",
    "NO_ESCROW_ACTION",
    "NO_CLIENT_PROMISE",
    "NO_CONTRACT_EXECUTION",
    "NO_CAEM_STATE_MUTATION",
    "NO_ATP_STATE_MUTATION",
}
declared_prohibited = set(package["properties"]["prohibitedEffects"]["items"]["enum"])
assert required_prohibited <= declared_prohibited

rows = [
    json.loads(line)
    for line in FIXTURES.read_text(encoding="utf-8").splitlines()
    if line.strip()
]
assert len(rows) == 26
assert len({row["id"] for row in rows}) == 26
assert {row["id"] for row in rows} == {f"FP-{i:03d}" for i in range(1, 27)}
assert all(
    row["expected"]
    in {"PASS", "REFUSE", "REQUIRES_POLICY", "REQUIRES_REFRESH", "REQUIRES_REVIEW", "UNDER_SPECIFIED"}
    for row in rows
)

print(
    f"PASS {len(EXPECTED_SCHEMAS)}/4 schemas + "
    f"{len(rows)}/26 fixtures + "
    f"{len(required_prohibited)} required prohibited effects"
)
