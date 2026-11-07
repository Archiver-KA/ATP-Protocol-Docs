# ATP v2.4 R-A finite conformance model

**Result, 18 September 2026: 57/57 named CTL properties true; 15/15 semantic model mutants
killed with counterexample traces.** This is a finite model of selected R-A behavior. It is not
a proof of Solidity, EVM execution, signature cryptography, full-width accounting, implementation
refinement, whole-protocol safety or an onchain deployment.

The canonical campaign ran from `2026-09-18T06:41:32.077160+00:00` to
`2026-09-18T06:42:37.682543+00:00`. NuSMV reported a total transition relation and **194,634 reachable
states**, with system diameter 18. These are model states including monitors and ghost state, not
a count of concrete Ethereum states. BDD checking covers the complete reachable finite model;
18 is its diameter, not a bounded-exploration cutoff. No fairness assumption is imposed.

## Artifacts and reproduction

- [Model](atp_ra.smv), SHA-256
  `ef667ae9e6ae660ab2cce80fef762244acc851eec36e832070f19bfcdf8a9fb3`.
- [Canonical manifest](evidence/20260918T064132018197Z/manifest.json), SHA-256
  `8f757965933c0b346d3503ac08ef3351143882d2fb8f2b8c1ed9470256120b6a`.
- [Verified evidence binding and complete property/source map](evidence-binding.json).
- [Private runner](run_model.py), with an exact copy retained in the canonical evidence directory.
- [Evidence verifier](bind_evidence.py).
- [Baseline raw output](evidence/20260918T064132018197Z/baseline/stdout.txt) and
  [per-property verdict records](evidence/20260918T064132018197Z/baseline/result.json).

From the repository root:

```powershell
python formal/atp-v24/model-ra/run_model.py --mutants
python formal/atp-v24/model-ra/bind_evidence.py formal/atp-v24/model-ra/evidence/20260918T064132018197Z/manifest.json
```

The first command creates a new timestamped directory; it does not overwrite prior evidence.
The second revalidates the named canonical campaign against current source/model/runner bytes.
It regenerates only `evidence-binding.json`. A different campaign can be supplied explicitly.

NuSMV **2.7.0**, compiled 25 October 2024, is executed from the previously pinned local static ELF
`C:/ATPFormalTools/NuSMV-2.7.0-executable`, SHA-256
`73abf81cd9d49dbfe7d42c67001d33b6df0bb4b31fe68160a2b1804e95803743`.
The runner checks this hash before execution. Execution is local inside WSL Ubuntu with a cleared
environment and a fresh user/network namespace (`env -i`, `unshare -Urn`). It performs no downloads,
source upload, RPC request or credential forwarding. Limits per run are 768 MiB address space,
180 seconds CPU and 180 seconds wall time; no final run hit a limit.

Each named property is checked using `check_ctlspec -P <name>` with its own output file. NuSMV may
reorder a combined property run and normally prints formulas rather than their names, so the
runner does not assign names by output position. It requires exactly one verdict for every named
command, all expected files, a total transition relation and unchanged production source hashes.
The binding verifier rechecks raw hashes, named verdicts, exact mutant reconstruction and every
required counterexample. There are **912 captured verdicts**: 57 for the baseline and 57 for each
of the 15 mutants. Expected false mutant verdicts are not unresolved baseline failures.

All 34 current `src/**/*.sol` files are hash-bound at start and end. The map resolves 22 unique
declaration anchors in Core, ACM, award authority, fee engine and constants. Mapping a model
property to a declaration documents the intended correspondence; it does not prove equivalence.

## State and time abstraction

The initial atom is funded and `ACTIVE`; escrow and its asset lock already exist. It has either
the `EITHER_ROOT` or `DISABLED` opening preset, fixed throughout the run. The model covers:

- Core `ACTIVE -> DISPUTED -> FINALIZED`, with active challenge timeout as a separate ordinary
  finalization route.
- ACM `NONE -> NEGOTIATION -> ARBITRATION -> CONSUMED`, including consensus that consumes directly
  from Negotiation and award that automatically advances a stale Negotiation phase before consumption.
- Permissionless `advanceCase` and disputed `executeTimeout`; these change procedure only.
- At most one notice from each root and one matching Case Authority attestation in Arbitration.
- Exact consensus signer pairs, required Sinera Execution caller for mixed routes, and independent
  awards from exactly two distinct members of the fixed three-member committee.
- Transaction commit/revert at the combined Core/ACM/settlement observation boundary; fee route
  tags, source/route agreement, finality count and trace sequence.

Before opening, four monotonic clock classes distinguish before execution, exact execution,
inside the challenge window and at/after challenge expiry. Opening is allowed only for an exact
root and `executionDeadline <= now < challengeDeadline`. After a successful opening, time is
normalized to that case's own opening timestamp:

| Model clock | Meaning | Representative offset for a two-day negotiation window |
|---:|---|---:|
| 0 | Opened | 0 seconds |
| 1 | Tn − 1 second | 172,799 seconds |
| 2 | Tn | 172,800 seconds |
| 3 | Tn + 1 second | 172,801 seconds |
| 4 | Tf − 1 second | 1,382,399 seconds |
| 5 | Tf = Tn + 14 days | 1,382,400 seconds |
| 6 | Tf + 1 second | 1,382,401 seconds |
| 7 | Later final-stage interval | Any later representative |

The source constant `FILING_WINDOW = 14 days` is mapped and hash-bound. The finite checker verifies
the order and equality boundaries represented by these classes; it does not prove arbitrary
timestamp arithmetic, uint64 overflow handling, or a cutoff theorem for every negotiation duration.
`TICK` is an environmental step distinct from a transaction, so block time does not advance inside
one modeled transaction. The final time class saturates; after finalization, time becomes irrelevant
to the projected contract state. Signature expiry is a separate per-package `PAST / EXACT / FUTURE`
relation, with strict acceptance only for `FUTURE`, allowing a fresh package at any live stage.

The `offchain_award` flag is ghost state representing an award signed outside the chain. It is not
an ACM storage field and gives no onchain priority. Monitoring fields such as `last_*` and
`bad_*` are also not contract state. Stutter/terminal checks compare the projected storage fields,
excluding those monitors and external ghost state.

Trace sequence ranges from zero to six: open, procedural advance, two root filings, one
attestation and one consumption. A stale-phase award adds both the advance and award entries.
This checks sequence bookkeeping, not cryptographic trace-root reconstruction or event ordering
inside Solidity/EVM callbacks.

## Properties and meaningful witnesses

The [binding file](evidence-binding.json) contains every exact formula and source anchor. Its
**28 safety/availability properties** include opening restrictions, Core/case agreement, one finalization,
terminal immutability, abstract settlement effects, timestamp-based mixed cutoff, award eligibility,
exact quorum and consensus coalitions, signature validity requirements, exact callers, strict expiry,
required package fields, no disputed timeout payout, failed-call stutter, procedure/economics separation,
fee/source route tags and auto-advance trace increments.

Availability formulas use `EX`: from each live state a successful next transaction *exists* if the
required parties provide valid inputs and external settlement succeeds. They do not say an
adversarial scheduler or refusing signers will take that transition. In particular, Buyer+Seller
remains available after Tn/Tf and a signed offchain award; eligible awards remain available without
filing or attestation. Failed settlement leaves a state from which a valid retry exists.

The **29 witness properties** demonstrate both root openers; the disabled-policy active timeout;
both mixed routes just before Tn; rejection exactly at Tn even while phase is stale; award rejection
at Tf−1; award execution at Tf and Tf+1; all three committee pairs; permissionless relay; three
economic outcome labels; both first-finality orders; valid filing/attestation; exact and past expiry
rejection; rejected direct consumption; and settlement failure without finalization.

Boundary-rejection witnesses require all other modeled preconditions to be valid, so an unrelated
bad signature cannot satisfy the Tn/Tf or expiry witness. Both opening presets are initial states;
opening-dependent `EF` witnesses are explicitly conditional on the enabled preset. NuSMV checks
each formula in every initial state, including the enabled state where the witness antecedent is
true. This prevents disabled-policy initial states from being mistaken for missing enabled paths.

`W_FINAL_STAGE_CAN_STALL` positively checks the existence of an infinite path remaining in the final
dispute stage. No automatic economic outcome is available. Progress remains conditional on a valid
Buyer+Seller package or quorum award, functioning settlement dependencies, and transaction inclusion.

## Model mutations

These mutations change only archived model text. No Solidity mutation or source exploit is claimed.
Every required property below became false with a retained NuSMV counterexample; additional false
properties, if any, are recorded in the manifest.

| Model mutation | Required detector property |
|---|---|
| Mixed route accepts at Tn | `P_MIXED_TIMESTAMP_CUTOFF` |
| Award accepts at Tf−1 | `P_AWARD_TIMESTAMP_CUTOFF` |
| Duplicate award signer allowed | `P_AWARD_EXACT_QUORUM` |
| Only one valid award signature required | `P_AWARD_EXACT_QUORUM` |
| Outsider treated as committee member | `P_AWARD_EXACT_QUORUM` |
| Noncanonical award encoding accepted | `P_AWARD_EXACT_QUORUM` |
| Expiry comparison accepts exact deadline | `P_EXPIRY_STRICT` |
| Mixed route allows wrong submitter | `P_EXACT_CALLERS` |
| Consensus accepts a wrong coalition | `P_CONSENSUS_EXACT_PAIR` |
| Signed offchain award blocks BS | `P_BS_REMAINS_AVAILABLE`, `W_BS_BEATS_OFFCHAIN_AWARD` |
| Filing/attestation vetoes award | `P_AWARD_AVAILABLE_FROM_TF`, `W_AWARD_TF_STALE_NO_FILING` |
| Disputed timeout synthesizes payout | `P_TIMEOUT_NO_DISPUTE_PAYOUT` |
| Failed settlement consumes case | `P_REVERT_STORAGE_STUTTER`, `P_CORE_CASE_PAIR` |
| Consumed/finalized atom may finalize again | `P_FINALITY_AT_MOST_ONCE`, `P_TERMINAL_IMMUTABLE` |
| Stale-phase award omits advance trace entry | `P_AWARD_AUTO_ADVANCE_TRACE` |

## Assumptions and remaining proof obligations

1. **One already admitted atom and frozen builtin wiring.** Creation, root admission proofs,
   revisions, cancellation, delegated actions, config governance/rotation/drain, arbitrary configured
   modules and cross-atom shared resources are outside this lane.
2. **Accepted actor identities are distinct.** The model names roots, Approval, Execution, Case
   Authority and three committee members as separate identities. Constructor/profile/actor checks
   establishing that mapping require their own source proof.
3. **Signature and hash validation are abstract results.** `first_signature_valid`,
   `second_signature_valid`, `canonical_proof`, `bindings_match` and `nonzero_hashes` represent
   validation outcomes. The model requires them appropriately; it does not implement ECDSA,
   ERC-1271, ABI decoding, domain hashing or every replay dimension. Mutable ERC-1271 policy and
   compromised authorized signers remain separate trust issues.
4. **Economics are abstract.** A valid decision is a Release/Refund/Split label plus
   `valid_economics`. Amount arithmetic, 5%/15% rounding, exact token deltas, fee claims, solvency
   and asset quantity/disposition rules need F24-2 and production-linked proofs. `P_FEE_ROUTE`
   checks only the rate tag selected by the authenticated route.
5. **Atomic EVM composition is modeled, not proved.** `external_ok` nondeterministically permits
   the combined commit or forces a revert. Stutter assertions check this abstract transition;
   they do not establish correctness of actual nested calls, reentrancy barriers, gas handling
   or every external failure location. F24-4 must discharge that implementation link.
6. **Finite time quotient and no fairness.** Timestamp order classes and expiry relations are
   tested exhaustively in this finite abstraction. There is no theorem showing every concrete
   uint64 timestamp trace refines the quotient, and no universal liveness claim.
7. **No receipt/metadata proof.** The lane observes source/route and trace count, not the full
   receipt projection, metadata revisions, offchain factual correctness or a deployed chain.

The source-declaration map and snapshots make the intended conformance review auditable. They
do not discharge the source-to-model simulation, callback composition or compiler/EVM obligations.
G5 cannot be closed merely by this result; the broader [formal inventory](../FORMAL_INVENTORY_2026-09-18.md)
lists the remaining work packages.

## Preserved development attempts

Earlier attempts remain under `evidence/` and are not canonical:

- `20260918T063449721065Z`: parser rejected the reserved symbol `S`; signer names were corrected.
- `20260918T063545602535Z`: witnesses were incorrectly demanded from the disabled opening preset,
  and the runner initially expected names in aggregate output. Conditional witnesses and named
  per-property commands corrected those modeling/tool-integration issues.
- `20260918T063731654815Z`: 49-property baseline passed before stronger rejection/retry/trace
  witnesses were added; superseded by the 57-property model.
- `20260918T063928954182Z`: the current 57-property baseline and the first 13 mutants completed,
  then a multiline mutation failed to match CRLF input. The runner was corrected to preserve input
  line endings and the entire campaign was rerun, producing the canonical 16 complete runs.

None of these harness issues is reported as a current production vulnerability. They are retained
to distinguish genuine tool/model failures from the final verified campaign.
