# Documentary Credit Boundary

## Purpose
Prevent a factual shipping/document discrepancy from being silently converted into a bank-payment or legal conclusion.

## Required separation

```text
UNDERLYING_PERFORMANCE
!= DOCUMENT_PRESENTATION
!= BANK_PAYMENT_STATUS
!= LEGAL/FRAUD-EXCEPTION_OUTCOME
```

## Skill behavior
The Skill may authenticate and compare documents, detect inconsistent shipment dates/quantities/parties/signatures, and verify external facts where legitimate sources exist.

It must not determine honor/refusal/reversal obligations, fraud exceptions, injunctions, restitution, rescission, damages, or liability without the applicable documentary instrument/rules, governing authority and legal review.

## Applicability gate
Do not assume a documentary rule set. Identify the incorporated instrument/rules, version where material, governing law/forum where material, and authoritative decision-maker before applying a procedural/legal consequence.
