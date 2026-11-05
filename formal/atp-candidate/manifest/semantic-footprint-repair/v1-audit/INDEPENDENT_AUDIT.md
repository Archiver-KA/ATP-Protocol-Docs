# Independent semantic-footprint repair audit — v1

Verdict: PASS

This is a bounded, read-only audit of the frozen proposal in
`formal/atp-candidate/manifest/semantic-footprint-repair/v1`. It approves the proposal as an exact
repair of the path gaps recorded by the frozen F0 semantic-footprint review. It does not approve a
shared-file mutation, prove source semantics, prove compiler or EVM correctness, or promote a CAEM
claim.

All 83 full claims remain OPEN. The proposal's own pre-application independent-review fields also
remain `OPEN`; this report is separate evidence and does not rewrite the frozen proposal.

## Independently reconstructed result

- catalog claims: 83
- claims changed: 53
- unchanged claims: 30
- path additions: 203
- path removals: 1
- concrete first-party additions: 146
- inherited additions reviewed: 46
- abstract-context additions: 11
- critical claims reviewed: 19
- critical addition references reviewed: 147
- catalog pairs: 201 -> 403
- shared catalog mutation: none
- shared source-map mutation: none

The reconstruction did not trust the proposal's summary counters. For every claim it compared the
current path list with the frozen catalog and baseline review, reconstructed additions from
`missing_paths`, reconstructed removals from `declared_but_not_required_paths`, rebuilt the proposed
ordered list, and compared that list with the repaired preview. The 53 changed catalog rows differ
only in `source_footprint`; every other byte of each property row is unchanged after normalizing that
fragment.

Consequently, formulas are UNCHANGED, assumption dependencies are UNCHANGED, witnesses/targets and
artifact fields are UNCHANGED, and statuses remain OPEN.

## Critical semantic review

The 19 `CRITICAL` baseline rows contain 147 proposed addition references. The audit reviewed the
complete claim/path set in `critical-addition-review.csv`, not a sample. Every addition has a direct
relationship to mutable state, an authorization/call path, a projection, an arithmetic rule, or the
explicit concrete context named by its formula:

- `S1`, `S2`, `LIFE-10`, `R1`, and `R2` add the omitted admission, module, resource, adapter, and
  inherited transition surfaces required by their whole-transition quantification.
- `S5`, `CFG-02`, and `AUTH-05` add exact-caller, module-backlink, role-constant, membership, and
  deployment-wide role-transition surfaces.
- `C2`, `R3`, `ATOM-05`, and `ATOM-06` add omitted replay, configuration, policy, resolution,
  projection, callback, batch, and rollback state.
- `PAY-07`, `PAY-11`, and `ASSET-07` add the independent fee acceptance, hostile-token entry
  surface, and payout-before-entitlement call-order paths.
- `CFG-05` adds each old-config drain component, and `REC-03` adds the inherited ERC-721 transfer,
  approval, safe-transfer, and burn routes that dispatch through the receipt override.

No irrelevant addition or missing baseline-requested addition was found in these 147 references.

## Inherited-library review

All 46 inherited additions were reviewed individually in `inherited-addition-review.csv` and were
found semantically relevant. The reviewed implementation families are:

- `AccessControl`: `onlyRole`, membership, grant, revoke, renounce, and role events.
- `Pausable` and `ReentrancyGuard`: pause storage/guards and non-reentrancy guard state.
- `ERC20` and `ERC20Permit`: SIN balance, allowance, transfer, approval, and permit transitions.
- `ERC721`: receipt mint/owner/approval/transfer/safe-transfer/burn dispatch.
- `SafeERC20`: optional-return token calls, revert propagation, allowance reset, and callback-bearing
  transfer paths.
- `Clones`: deterministic SessionExecutor minimal-proxy creation.
- `SignatureChecker`: EOA and ERC-1271 identity branches.
- `Math`: full-precision `mulDiv` fee and payout arithmetic.

This review treats catalog `source_footprint` entries as the semantic roots required by the frozen F0
review, not as a complete transitive Solidity import closure. Exact line/symbol anchors, external
token or ERC-1271 environment semantics, compiler linkage, and any additional dependency anchors
discovered while constructing proofs remain later OPEN obligations.

## PAY-07 removal

The single removal is correct:

`CAEM-PAY-07 -> src/libraries/ATPConstants.sol`

`ATPConstants` contains protocol/version and delegated-action constants but no fee-rate symbol.
The proposed footprint retains `SettlementFeePolicy` and adds `SettlementEngine`, `AtomCore`, and
`ATPTypes`, which respectively define 150/250 bps, independently accept those values, admit/store
the snapshot, and define its fee class/value representation. No other path is removed.

## Abstract underclaim controls

CAEM-C4: ABSTRACT context only; full claim OPEN

Its four additions remain classified `ABSTRACT_CONTEXT`; they do not discharge generic-N lifting,
the full parametric transition, frame, aggregate-delta induction, or concrete refinement.

CAEM-L1: ABSTRACT context only; full claim OPEN

Its seven additions remain classified `ABSTRACT_CONTEXT`; they do not discharge scheduler fairness,
transaction inclusion, token liveness, knowledge, drain persistence, or non-vacuity.

Both rows retain `ABSTRACT_ONLY` as their baseline adequacy label and
`ABSTRACT_CONTEXT_EXPANDED_ABSTRACT_PROOF_OPEN` as their proposal disposition.

## Corrections and application boundary

Corrections to the frozen v1 delta: none.

PASS is conditional on the already frozen application protocol, not a release approval. If the
proposal is later applied, the 53 catalog replacements and 204 source-map worklist operations must
be reviewed and applied together from the exact frozen hashes. All 203 new pairs still require real
line/symbol anchors; the obsolete PAY-07 pair must be removed; regenerated coverage and completeness
indexes and all shared validators must pass; and a new post-application semantic review must be
performed.

Applying only the catalog preview, treating worklist rows as completed anchors, promoting C4/L1, or
treating this PASS as source/bytecode/CAEM proof would invalidate the audit conclusion. Formal
release remains blocked.

## Reproduction

From the repository root:

```powershell
& .\formal\atp-candidate\manifest\semantic-footprint-repair\v1-audit\validate-v1-audit.ps1
```

Expected terminal line:

```text
SEMANTIC_FOOTPRINT_REPAIR_V1_INDEPENDENT_AUDIT_OK verdict=PASS claims=83 changed=53 additions=203 removals=1 first_party=146 inherited=46 abstract_context=11 critical_claims=19 critical_refs=147 pairs=201->403 formulas=UNCHANGED assumptions=UNCHANGED statuses=OPEN c4=ABSTRACT_ONLY l1=ABSTRACT_ONLY
```
