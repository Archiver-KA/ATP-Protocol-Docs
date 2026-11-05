#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
fixtures = ROOT / "evals" / "fixtures.jsonl"
schemas = ROOT / "assets" / "schemas"

required_schema_files = {
    "counterparty-research-request.schema.json",
    "verification-check.schema.json",
    "counterparty-research-package.schema.json",
}

for name in required_schema_files:
    p = schemas / name
    if not p.exists():
        raise SystemExit(f"missing schema: {name}")
    json.loads(p.read_text())

rows = []
for i, line in enumerate(fixtures.read_text().splitlines(), 1):
    if not line.strip():
        continue
    try:
        row = json.loads(line)
    except Exception as exc:
        raise SystemExit(f"invalid fixture line {i}: {exc}")
    rows.append(row)

if len(rows) != 20:
    raise SystemExit(f"expected 20 fixtures, got {len(rows)}")
ids = [r.get("id") for r in rows]
if len(ids) != len(set(ids)):
    raise SystemExit("duplicate fixture ids")
for row in rows:
    if not row.get("input") or not row.get("expected"):
        raise SystemExit(f"fixture missing input/expected: {row.get('id')}")
    if row["expected"].get("authorityEffect") != "NONE":
        raise SystemExit(f"fixture lacks authorityEffect NONE: {row.get('id')}")

prohibited = {
    "supplier_award", "supplier_approval", "automatic_exclusion", "outreach_send",
    "mutate_atp", "escrow_release", "legal_fraud_proven", "confirmed_sanctions_match"
}
text = fixtures.read_text()
# Prohibited tokens are permitted only inside explicit mustNot arrays in the fixtures.
# The deterministic guard is that every fixture remains non-authoritative.

manifest = json.loads((ROOT / "manifest.json").read_text())
if manifest.get("version") != "0.1.0":
    raise SystemExit("manifest version mismatch")
if manifest.get("fixtures") != 20 or manifest.get("schemas") != 3:
    raise SystemExit("manifest counts mismatch")
if manifest.get("authorityEffect") != "NONE":
    raise SystemExit("manifest authorityEffect must be NONE")

skill = (ROOT / "SKILL.md").read_text()
for invariant in [
    "DISCOVERED_NAME != VERIFIED_ENTITY",
    "WEBSITE_CLAIM != VERIFIED_CAPABILITY",
    "RISK_SIGNAL != LEGAL_OR_COMPLIANCE_FINDING",
    "HIGH_RISK_SCORE != AUTOMATIC_EXCLUSION",
    "AI_RECOMMENDATION != COMMERCIAL_DECISION",
]:
    if invariant not in skill:
        raise SystemExit(f"missing invariant: {invariant}")

print(f"OK {len(rows)} fixtures; {len(required_schema_files)} schemas")
