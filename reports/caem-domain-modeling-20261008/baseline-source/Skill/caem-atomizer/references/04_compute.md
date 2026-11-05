# Compute & Cloud Capacity Profile

## Use when
GPU/CPU hours, storage, bandwidth, reserved capacity, job execution, cloud credits, uptime commitments, or autonomous compute procurement are involved.

## Object fields
Resource class, accelerator/instance type, region, capacity, duration, usage unit, workload constraints, availability target, pricing rule.

## Roles
`COMPUTE_PROVIDER`, `CONSUMER`, `PAYER`, `RESOURCE_BENEFICIARY`, `METER_SOURCE`, `SLA_MONITOR`, `DELEGATE`.

## Patterns
### On-demand
Usage -> meter -> exact settlement.

### Reservation
Capacity reservation -> reservation payment -> provider availability entitlement -> consumption within term.

### Prepaid credits
Payment -> credit entitlement -> usage consumes entitlement.

### Workload execution
Specific job/result may be independently finalizable from general capacity billing.

### SLA credit
Availability evidence -> authorized eligibility decision -> credit/recovery.

## Unknown future usage
Use standing intent/policy + future meter. Never create an executable atom whose final usage quantity remains unknown.

## Machine evidence
Resource allocation logs, usage meters, uptime metrics, job completion records, API events. Machine readability does not remove the need to identify evidence authority/provenance.

## Replanning
Provider failure may lead to a new replacement compute commitment. Do not erase the failed original.

## Material changes
Resource class, region, unit price, reservation duration, capacity, counterparty, SLA terms, settlement asset.

## External boundaries
Do not infer benchmark accuracy, provider fault, legal SLA entitlement, data locality compliance, or security certification from telemetry alone.

## Blockers
Unknown resource/region when material; missing meter provenance; unbounded spend; SLA remedy dependent on undefined measurement source.
