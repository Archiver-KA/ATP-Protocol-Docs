# ATP v2.1 stage-machine formal-evidence supersession notice

Date: 2026-08-20

Status: **EVIDENCE-BOUNDARY NOTICE / ALL PRE-V2.1 EVIDENCE SUPERSEDED**

## Purpose

Protocol `2.1.0` and EIP-712 version `2.1.0` implement the current dispute-gated consensus
transition system. Normative semantics live only in
[`docs/ATP_PROTOCOL_SPECIFICATION.md`](../../docs/ATP_PROTOCOL_SPECIFICATION.md); the derived
source-linked review map is
[`docs/ATP_PROTOCOL_STAGE_MACHINE.md`](../../docs/ATP_PROTOCOL_STAGE_MACHINE.md). Current gate
status is owned by
[`docs/ATP_RELEASE_SECURITY_GATES.md`](../../docs/ATP_RELEASE_SECURITY_GATES.md). This notice sets
the evidence boundary before any formal lane is regenerated.

Existing pre-v2.1 formal files and artifacts are deliberately left unchanged so their historical
hashes, commands and conclusions remain auditable. This notice does not relabel or rewrite those
artifacts in place; it prevents their prior labels from being interpreted as v2.1 claims. In
particular, the existing `ATP_Formal_Verification_Master_Plan.md` body and its model/result counts
describe a superseded source line and are retained as methodology and history only.

## Superseding changes

The v2.1 implementation changes formal inputs and security semantics, including:

- protocol/domain version and typed policy hashes;
- public dispute-opening presets `DISABLED` and `EITHER_ROOT`, with fail-closed `UNSET`;
- exact Buyer or Seller root opening under `EITHER_ROOT`, with opening procedural only;
- no consensus settlement from `ACTIVE`; an exact root must first open a case and move the Atom to
  `DISPUTED`;
- replacement of the global-resolver `ResolutionManager` path by per-atom
  `ArbitrationCaseManager` actors and phases;
- exact Buyer+Seller, Sinera Approval+Buyer, and Sinera Approval+Seller signature coalitions with
  no partial approvals; either mixed route additionally requires the exact Sinera Execution caller;
- canonical first-successful-transaction ordering for competing valid transitions and packages;
- explicit `NEGOTIATION -> FILING -> ARBITRATION` procedure, root filing notices, exact Case
  Authority attestation, and unbounded filing/arbitration phases;
- absence of any no-filing payout, stale split, mediated/conflicted decision state, on-chain award, review,
  replacement, withdrawal, stay, or lift path;
- exact-Core atomic consensus consumption followed by Core finality and settlement in the same
  reverting transaction;
- timeout results that distinguish nonterminal case progress from atom finalization;
- disputed timeout/phase progression that never synthesizes monetary or asset economics;
- config-bound three-contract AuthorityProfile separation, case-genesis and ordered trace
  commitments, complete finalization routes, and Receipt projection;
- zero execution duration with a strictly positive challenge window; and
- removal of `ATP_RESOLVER` and any global decision role from deployment.

These changes invalidate transition relations, actor sets, authorization predicates, deadlines,
hash/domain assumptions, refinement maps, mutation sets, deployment closures and trace anchors from
the earlier source line.

## Evidence classified as historical

For protocol v2.1, all results produced against an earlier ABI, source graph, policy/hash schema,
actor set, transition relation, compiler input, or deployment are historical regardless of their
prior pass label, including:

- Foundry source-link bridges, fuzz/invariant totals, fork runs and soak runs;
- Slither, Mythril, SMTChecker and any other static/symbolic report;
- MCMAS, NuSMV and other finite-state models or mutants;
- Isabelle/HOL theories, sessions and clean-build outputs;
- Halmos/private-prover predicates, paths, sentinels and mutations;
- claim indexes, semantic-footprint maps, source anchors and coverage counts;
- concrete-to-CAEM alpha/refinement/composition inventories and exception ledgers;
- compiler standard-json captures, build-info replays, source/runtime links and bytecode hashes;
- proof manifests, release-link status and independent gap-audit conclusions; and
- the BSC Testnet chain-97 deployment, receipts, manifest and readback results.

The artifacts can still be reused as methodology, tooling setup, historical regression ideas and
audit trail. They cannot be cited as proving, testing, refining, reproducing or deploying the v2.1
state machine.

## Required v2.1 regeneration sequence

1. Freeze the normative semantics in `docs/ATP_PROTOCOL_SPECIFICATION.md` and reconcile the
   derived Stage Machine against it and the source.
2. Freeze exact v2.1 source, compiler/settings, dependency and generated-artifact manifests.
3. Rebuild the normative Core/ACM transition relation, actor model and exact deadline semantics.
4. Rebuild EIP-712/domain, policy, AuthorityProfile/authority-set, case-genesis, decision, context,
   trace, and Receipt models.
5. Regenerate executable boundary, dispute-gating, coalition/caller, filing/attestation,
   no-synthesized-economics, rollback, hostile-callback, multi-atom and config-drain tests.
6. Regenerate MCMAS/NuSMV/Isabelle/private-prover models and mutants against the frozen v2.1
   relation.
7. Rebuild source-entrypoint traceability and executable refinement/composition coverage, including
   every new ACM entry point and changed Core/TimeExecutor path.
8. Regenerate static/symbolic analysis, compiler-input captures, artifact/bytecode provenance and
   source-to-EVM evidence.
9. Obtain an independent whole-protocol semantic review and close all accepted findings.
10. Deploy a wholly fresh, creation-paused v2.1 testnet stack and regenerate manifest/readback,
    canary, persistent soak and incident-rehearsal evidence.

Each result must bind the exact frozen v2.1 commit/artifact set and state its scope and limitations.
No aggregate count is accepted unless its claim-to-source and source-to-artifact links are also
regenerated for v2.1.

## Evidence-boundary conclusion

Every pre-v2.1 result listed above remains historical unless it is regenerated and bound to the
approved v2.1 candidate. This notice does not own a live release verdict. Read the current gate
state only from
[`docs/ATP_RELEASE_SECURITY_GATES.md`](../../docs/ATP_RELEASE_SECURITY_GATES.md).

The historical chain-97 stack must remain paused/unfunded and must not be upgraded, promoted or
combined with a v2.1 deployment.
