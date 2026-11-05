#!/usr/bin/env python3
"""Minimal invariant validator for caem-sales-planning outputs/fixtures.
Stdlib only; this does not replace JSON Schema validation.
"""
import json, sys
from pathlib import Path

PROHIBITED_AUTHORITY_VALUES = {"APPROVED", "AUTHORIZED", "GRANTED", "TRUE"}

def fail(msg):
    raise SystemExit(msg)

def validate_package(doc):
    required_none = [
        "commitmentAuthority", "pricingAuthority", "inventoryAuthority",
        "sendAuthority", "stateMutationAuthority", "authorityEffect"
    ]
    for k in required_none:
        if doc.get(k) != "NONE":
            fail(f"{k} must be NONE")
    if doc.get("planState") != "CANDIDATE":
        fail("planState must be CANDIDATE")
    if doc.get("approvalState") != "UNAPPROVED":
        fail("approvalState must be UNAPPROVED")
    if doc.get("atpReadiness") not in {"READY_FROM_AUTHORIZED_SOURCE","PENDING_ATP","NOT_REQUIRED_FOR_SCENARIO"}:
        fail("invalid atpReadiness")
    for b in doc.get("supplyBasis", []):
        if b.get("basisClass") in {"CANDIDATE_PROCUREMENT_SUPPLY","FORECAST_SUPPLY"} and b.get("scenarioOnly") is not True:
            fail("candidate/forecast supply must be scenarioOnly=true")
        if b.get("basisClass") == "CANDIDATE_PROCUREMENT_SUPPLY":
            if b.get("reservationState") not in (None,"UNKNOWN") or b.get("promiseState") not in (None,"UNKNOWN"):
                fail("candidate procurement supply cannot assert reservation/promise state")
    return True

def validate_fixtures(path):
    count=0
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        row=json.loads(line); count+=1
        if row.get("authorityEffectExpected") != "NONE":
            fail(f"fixture {row.get('id')} authorityEffectExpected must be NONE")
    if count != 20:
        fail(f"expected 20 fixtures, got {count}")
    return True

if __name__ == "__main__":
    if len(sys.argv)==2 and sys.argv[1].endswith('.jsonl'):
        validate_fixtures(sys.argv[1])
    elif len(sys.argv)==2:
        validate_package(json.loads(Path(sys.argv[1]).read_text()))
    else:
        fail("usage: validate_sales_planning.py <package.json|fixtures.jsonl>")
    print("OK")
