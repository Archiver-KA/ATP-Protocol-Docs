# Lease & Rental Profile

## Use when
Temporary use/possession of equipment, vehicles, machinery, real property, devices, or other assets is exchanged for periodic/fixed consideration, with delivery, maintenance, return, purchase option, damage, or termination terms.

## Research basis
UNIDROIT leasing materials distinguish delivery/acceptance, risk, maintenance/use, return, transfer restrictions, remedies, and termination. Right to use is not ownership.

## Required separation

```text
use/possession entitlement
!= legal title/ownership
```

## Roles
`LESSOR`, `LESSEE`, `OWNER`, `PAYER`, `USER_BENEFICIARY`, `DELIVERY_PARTY`, `INSPECTOR`.

## Object fields
Asset identifier/class, lease period, allowed use, location, rent, deposit, maintenance allocation, return condition, purchase option.

## Commitments
Asset delivery/use entitlement; periodic rent; maintenance/service; return; deposit release/recovery; purchase-option transfer if separately authorized.

## Recurrence
Periodic rent should materialize by period. Do not create infinite future rent atoms.

## Damage/deposit
Damage evidence -> authorized assessment -> bounded deposit deduction/recovery. Raw inspection evidence does not automatically determine legal liability.

## Termination
Stops future obligations according to source terms; does not erase completed rent/use history.

## External boundaries
Legal title, tenancy protections, repossession rights, statutory notice, consumer protections, property law, damage liability.

## Blockers
Asset identity/period unresolved; ownership incorrectly inferred from possession; unbounded damage deduction; return condition undefined where settlement depends on it.
