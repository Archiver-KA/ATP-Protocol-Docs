## ATP 2.5.0 candidate integration

For eligible USDT/USDC sales, use the normal Buyer-funded escrow for the full gross amount.
The Seller root may separately choose SIN for the ordinary fee by setting an Atom-specific cap
and expiry. On EVM, the Seller also authorizes the snapshotted SettlementEngine to pull SIN. On
Solana, the Seller chooses a SIN source account and approves the canonical per-Seller debit delegate
as a separate SPL action. The source and cap are enforced separately for each Atom.
Neither step prefunds SIN. Commercial delegation does not grant the right to opt in.

The EVM token allowance or Solana SPL delegated amount is one amount shared by all of the Seller's
elected Atoms, and it is separate from each Atom's cap. ERC-20 `approve` and SPL `Approve` replace
the amount instead of adding to it. When electing for a further Atom, a wallet should raise the
amount to the current amount plus the new Atom's need, not set the new need alone. Two Atoms that
each need 113 SIN require an amount of 226, and an absolute 113 leaves the second release on the
stablecoin fee after the first collects. Revoking the amount stops SIN debits for every elected
Atom that shares it. On EVM, the SDK's `prepare.sinFeeApproval` accepts only `{ increaseBy }` or
`{ revoke: true }` and refuses a generic approval of the SettlementEngine; see the
[EVM SDK reference](sdk/api-reference.md#atp-250-candidate-seller-paid-sin). On Solana, the SDK
`SinFeeAllowance` option builds the sum with `additionalAllowance`; see the
[Solana SDK reference](sdk-solana/api-reference.md#atp-250-candidate-seller-paid-sin).

Show the maximum SIN debit, quote expiry and the stablecoin fallback before election. Successful
SIN collection leaves the Seller's entire stablecoin escrow intact and funds the company and
ecosystem SIN claims. Otherwise eligible ordinary release, including timeout, proceeds with the
250 BPS stablecoin fee. A disputed release charges its dispute fee in the escrow token.
Reconcile the actual fee token and amounts from the committed settlement and subsequent claim
payments. See the [candidate integration summary](ATP_V25_STABLECOIN_SIN_FEE_CANDIDATE.md).

## ATP 2.4 integration reconciliation

This non-normative addendum describes ATP 2.4 integration. The retained v2.2 guide below is a historical integration baseline. Its v2.2 typed-data instructions and description of disputed settlement are not sufficient for an ATP 2.4 client. The original guide remains intact for traceability.

Current protocol and EIP-712 domain version is **2.4.0**. Regenerate exact ABI, intent/policy structures, authority and case commitments, typehashes and signing payloads from the normative specification and bind them to the exact accepted deployment. Changing a version string or substituting an address in the older payload does not establish compatibility.

AtomCore remains the sole lifecycle writer. ArbitrationCaseManager handles current dispute procedure and award verification; ArbitrationAwardAuthority verifies the immutable committed 2-of-3 committee. Buyer+Seller consensus remains available at 5% in both live dispute phases. Mixed Sinera+root at 15% requires its configured execution authority and closes at Tn. An independent award at 15% becomes eligible at Tn + 14 days, where Tn = openedAt + negotiationWindow; any relayer may submit a valid committee-signed package. Filing does not veto an eligible award. There is no terminal arbitration timeout; first valid successful finalization wins. Relayer submission does not grant dispute authority to a session delegate.

Fees in current settlement are separate claims: ordinary completion creates company/ecosystem claims; a dispute route creates a DISPUTE claim payable to the snapshotted disputeFeeTreasury and has zero ordinary company/ecosystem fee. A full disputed refund still bears its route fee. Apply the normative integer rounding. Claim creation is not cash collection or final distribution; failed collection does not undo committed finality. Reconcile claims, successful transfers and off-chain distribution separately. The v2.2 paragraph referring to funds held at the configured wallet must not be read as proof that a v2.4 claim has already been collected.

Root/payer/refund separation, prospective root rotation, exact Vault approval and bounded session authority remain subject to the normative specification. This correction adds no action bit, provider capability or effectful permission. ATP_RELEASE_SECURITY_GATES.md alone owns release acceptance. Runtime compatibility and production promotion cannot be inferred from this guide.

[ATP normative specification](https://drive.google.com/file/d/1nN4Mba8Jqih0N2NAAmySPLx8lGLzQL9T/view) | [Documentation authority](https://drive.google.com/file/d/1Utx3RtNyJUQ76PsLU3WifKy169Jgg8t-/view) | [Release/security gates](https://drive.google.com/file/d/10iz0-99qz2PxVh8aXU4nDlLsRvrv1CmN/view)

---


# ATP Wallet, Funding, and Delegation Integration Guide

**Status:** **NON-NORMATIVE** integration guidance for protocol `2.2.0`  
**Audience:** wallet, checkout, funding, automation, and agent integrators  
**Not a protocol source of truth:** normative semantics live only in
[`ATP_PROTOCOL_SPECIFICATION.md`](ATP_PROTOCOL_SPECIFICATION.md). Exact implemented paths are mapped
by the derived [`ATP_PROTOCOL_STAGE_MACHINE.md`](ATP_PROTOCOL_STAGE_MACHINE.md). A conflict with
Solidity blocks release; this guide never resolves it.

This guide explains how an application can connect wallets, external funding, and bounded
automation to ATP without turning an identity provider, funding provider, planner, operator, or
webhook into a protocol authority. It intentionally does not specify a particular wallet or on-ramp
vendor.

## 1. Trust and ownership boundaries

ATP separates application identity from commercial authority:

```text
application account != root wallet != payer != delegate/operator
```

- A **root wallet** is the on-chain Buyer or Seller principal snapshotted into an Atom. It may be an
  EOA or an ERC-1271 contract wallet.
- A **payer** supplies escrow funding and is the immediate caller of an Atom creation entrypoint. A
  payer does not become the Buyer root or refund beneficiary merely by paying.
- A **session delegate** is the exact address authorized by one root-created delegation session.
- A **SessionExecutor operator** may trigger the executor's single bound purchase path. The executor,
  rather than the operator, is the on-chain session delegate and payer.
- Login IDs, linked-wallet records, wallet-provider policies, funding status, prompts, schedules, and
  webhook payloads are application state. None is ATP authority.

The implemented root, payer, signature, and refund checks are in
[`IntentValidator`](../src/core/IntentValidator.sol) and the lifecycle entrypoints are in
[`AtomCore`](../src/core/AtomCore.sol).

## 2. Root selection and rotation

An application should provision or connect wallets independently of ATP, then require an explicit
user choice before using one as the future default root.

For every linked external wallet, the application must verify control using a method appropriate to
that wallet type. Merely entering, discovering, or linking an address is not sufficient evidence that
it may act as an ATP root. Wallet ownership and recovery procedures remain integration concerns; ATP
validates only the address and the applicable ECDSA or ERC-1271 authorization.

The default-root selection belongs in application state, not in a mutable protocol-wide identity
mapping. Every Atom and delegation session binds its exact root on-chain. Consequently, changing an
application preference from Root A to Root B:

- affects only future intents and sessions;
- does not rewrite Root A Atoms;
- does not migrate, revoke, or otherwise modify Root A sessions; and
- does not give Root B authority over Root A sessions or executor funds.

The application should surface all live sessions and prefunded executors belonging to the old root
before changing the default. Root A must separately revoke its sessions and reclaim executor funds
when desired.

Wallet-provider or smart-wallet policies may add useful restrictions, but they are defense in depth.
They do not replace the on-chain checks in
[`DelegationManager`](../src/delegation/DelegationManager.sol). A root-wallet integration that permits
a service signer to call unrestricted direct-root entrypoints can bypass session bounds even if the
application intended the signer to use only `*WithSession` calls.

## 3. Funding remains outside the Atom lifecycle

External fiat, bridge, exchange, or wallet funding should complete into the selected wallet before
the application creates an Atom. A purchase draft or `funding_pending` record is not an Atom and must
not be represented as an ATP stage.

```text
external funding -> selected wallet -> authorized ATP creation -> EscrowVault
```

For prefunded automation, use a separate, explicit root action:

```text
external funding -> root wallet -> SessionExecutor working capital
```

Funding completion must not create a session, compile a prompt into authority, open a dispute, or
select a settlement result. Webhooks may update application status and trigger reconciliation, but a
webhook payload is never a signature or delegation. Any submitted ATP transaction must still pass
the contract's ordinary caller, signature, state, policy, and deadline checks.

Wallet and funding providers must be replaceable without changing AtomCore, escrow, settlement, or
delegation semantics. Claims about a particular provider's authentication methods, supported
networks, batching, gas sponsorship, custody model, policies, or on-ramp assets are intentionally
outside this document. If required, record them in a dated vendor runbook with primary-source links
and an explicit revalidation date.

## 4. Direct checkout and ERC-20 approval

Both direct and delegated creation require `msg.sender == intent.payer`. The protocol also requires
`intent.refundBeneficiary == intent.rootBuyer`; an external payer cannot redirect a later Buyer-side
refund.

The ERC-20 spender is the `EscrowVault` in the intent's active `configId`, not AtomCore. An integrator
must read the exact Vault address from
[`ProtocolConfigRegistry`](../src/config/ProtocolConfigRegistry.sol) and approve that address.
Approving AtomCore will not fund escrow.

For a consumer checkout, the safer default is an allowance equal to the Atom's exact `grossValue`,
not an unlimited standing allowance. A batch-capable contract wallet may place the exact Vault
approval and Atom creation in one atomic wallet transaction, but that is wallet behavior rather than
an ATP guarantee. Gas sponsorship likewise changes transaction UX, not ATP authority or settlement
accounting.

Token address, chain, active config, Vault address, fee snapshot, and resulting balance deltas must
all be checked as exact values. Token-admission and residual issuer risks are defined in the
canonical stage machine and threat model, not by an off-chain asset symbol or funding-provider
catalog.

For `quantity > 0`, the signed `assetId` must equal
`assetIdFor(rootSeller, objectRef)` under the active config's AssetRegistry; an `objectRef` label
cannot point at inventory registered under another object. Resolve and display that canonical asset
before signing. A `quantity == 0` intent must instead carry the zero asset id and
`AssetDisposition.NONE`.

Clients must regenerate v2.2 typed data and ABI bindings. The signed fee snapshot now includes
`disputeFeeBps`, `selfSettlementFeeBps`, and `disputeFeeTreasury` in addition to ordinary fees.
Present gross awards and net payouts distinctly: Buyer+Seller disputes deduct 5%, either Sinera
route deducts 15%, and even a full disputed Buyer refund pays that route's fee. Both fees are held
at the configured fee wallet; no ordinary company/ecosystem fee is added. Buyer bears any
one-unit fee remainder under specification Section 10.2. The 5% rate applies in every live case
phase. Read held-fee settlement events for reconciliation; they do not establish disbursement of
the external wallet balance.

## 5. Implemented delegation model

The exact structures and validation rules live in
[`ATPTypes.DelegationTerms`](../src/types/ATPTypes.sol) and
[`DelegationManager`](../src/delegation/DelegationManager.sol). The following is an integration
summary, not an alternative contract specification.

Only the declared root can create a session. A session binds one root, one exact delegate, one
`configId`, and one settlement-token address. Optional or mandatory bounds cover profile,
counterparty, object, asset and policy hashes; completion modes; time ranges; value, quantity and
unit price; period spending; and lifetime spending.

AtomCore is the only effective session consumer. Each successful consumption carries exactly one of
the five implemented action bits:

| Action bit | Root side | AtomCore entrypoint | New spend charged |
|---|---|---|---:|
| `BUY_CREATE_AND_ESCROW` | Buyer | `createAndEscrowWithSession` | `grossValue` |
| `SELL_ACCEPT_ORIGINAL` | Seller | `acceptOriginalWithSession` | zero |
| `SELL_PROPOSE_REVISION` | Seller | `proposeRevisionWithSession` | zero |
| `BUY_REACCEPT_TERMS` | Buyer | `acceptRevisionWithSession` | zero |
| `BUY_CONFIRM_COMPLETION` | Buyer | `confirmCompletionWithSession` | zero |

A single root-bound session cannot act for both opposing roots. Buyer and Seller automation require
separate sessions created by their respective roots. Creation authority does not imply revision
acceptance or completion authority, and completion additionally requires the Atom's
`ROOT_OR_DELEGATE` mode.

Terms-forming actions require an exact nonzero `resolutionPolicyScope`. Every action is checked
against the session's risk-value cap even when it adds no new spend. Period and lifetime spend
counters increase only for delegated creation, remain monotonic after a successful transaction, and
are not restored by a later refund. If a downstream operation reverts in the same transaction, the
session consumption also rolls back.

Seller-side sessions require a positive gross-value floor; an asset-scoped Seller session also
requires a minimum unit price. An asset-scoped Buyer session requires a maximum unit price.
Independently of scope, every Seller action with nonzero quantity reverts without a nonzero
`minUnitPrice`, so a counterparty- or object-only Seller session must set one to admit quantities.
These checks complement the exact scope, completion, duration, challenge-window, quantity, and
economic bounds in the session.

### 5.1 Lifetime and budget behavior

| Lifetime | Implemented behavior |
|---|---|
| `ONE_SHOT` | The first successful delegated action consumes the session, including a zero-spend acceptance or completion. |
| `UNTIL_TIMESTAMP` | Creation requires a future `validUntil`; the session is active only while `now < validUntil`. |
| `NO_EXPIRY` | No timestamp cutoff, but the session remains root-revocable and must pass the mandatory bounds below. |

Every `NO_EXPIRY` session requires:

- nonzero `maxPerAtom` and `maxPerPeriod`;
- positive `periodSeconds`;
- a nonzero `profileScope`; and
- at least one non-wildcard counterparty, object, or asset scope.

`objectScope` still resolves to exactly one canonical asset per Seller: creation binds `assetId` to
`assetIdFor(rootSeller, objectRef)`, so an object-scoped session cannot spend a different inventory
of the same Seller.

All sessions still bind a nonzero settlement-token address, a valid config, a nonempty subset of the
five known actions, completion modes, and valid time-policy ranges. `maxPerPeriod` and
`periodSeconds` must either both be zero or both be configured. A zero `lifetimeCap` means there is
no additional lifetime-spend cap; it does not disable per-Atom or per-period bounds.

Fixed periods are anchored to session creation time. Exact boundary ownership and the period-index
formula are maintained in
[`ATP_PROTOCOL_STAGE_MACHINE.md` §8.7](ATP_PROTOCOL_STAGE_MACHINE.md#87-delegation-lifetime-and-accounting-periods).

### 5.2 Revocation and direct-root continuity

The exact root may call `revokeSession(sessionId)` for one session or `revokeAll()` to advance its
epoch and invalidate every older session. Revocation is prospective:

- it prevents later delegated actions;
- it does not cancel or rewrite an Atom created by an earlier valid action;
- it does not restore consumed budget;
- it does not automatically transfer an executor balance; and
- it does not disable the root's direct Atom paths.

Direct-root actions remain subject to their ordinary Atom state, completion mode, policy, and
deadline checks. “Root continuity” does not create priority over an already ordered delegate
transaction; normal EVM transaction ordering determines which otherwise-valid transition executes
first.

## 6. Prefunded SessionExecutor

[`SessionExecutorFactory`](../src/delegation/SessionExecutorFactory.sol) and
[`SessionExecutor`](../src/delegation/SessionExecutor.sol) implement the narrow prefunded Buyer-create
model:

1. The root predicts an executor address from the root, operator, token, and salt.
2. The root creates a live session whose exact delegate is that predicted address.
3. The root asks the factory to deploy the executor and may then fund it with the bound token.
4. The operator may trigger only the executor's bound `createAndEscrowWithSession` selector.

The executor verifies the session ID, root Buyer, payer, refund beneficiary, token, and exact approval
amount. It obtains the config-snapshotted Vault address, grants that Vault an exact transient
allowance, calls AtomCore, clears the allowance, and verifies the exact token spend.

The root may call `sweepToRoot()` at any time to recover the executor's entire bound-token balance
without revoking the session. No delegate-selected recipient is available, and revoking or expiring
a session does not invoke `sweepToRoot()` automatically.

SessionExecutor is deliberately not a generic lifecycle proxy. Seller acceptance/revision and Buyer
reacceptance/completion are performed directly by the exact session delegate through the applicable
AtomCore `*WithSession` entrypoint.

## 7. Dispute authority is not delegated

The only public dispute-opening presets in v2.2 are `DISABLED` and `EITHER_ROOT`:

- `DISABLED` provides no opening route.
- `EITHER_ROOT` allows the exact root Buyer or exact root Seller to open while
  `executionDeadline <= now < challengeDeadline`.

There is no delegation action bit for dispute opening, filing, attestation, or consensus. A purchase,
revision, or completion session cannot acquire any of those powers. Consensus settlement is also
unavailable while the Atom is still `ACTIVE`; the exact disputed procedure and 2-of-3 routes are
defined only in the
[`canonical stage machine`](ATP_PROTOCOL_STAGE_MACHINE.md#6-dispute-procedure-procedural-escalation-not-custody-transfer).

Adding delegated dispute authority would change the protocol authority model and requires a new
reviewed protocol version. It must not be simulated as an application “preset.”

## 8. Product and vendor choices

The following may be useful product features, but ATP does not implement or attest them:

- embedded-wallet or smart-wallet provisioning;
- a particular authentication, custody, recovery, or ownership-proof flow;
- one-click checkout, transaction batching, or gas sponsorship;
- funding-provider selection, KYC state, asset availability, or webhook delivery;
- natural-language prompt interpretation, schedules, offer selection, or recurring-plan triggers;
- product labels such as “Fast Buy,” “consumer,” or “full M2M”; and
- an on-chain session “pause.”

A UI pause can stop an application's scheduler, but it leaves the on-chain session active. Sweeping
an executor reduces its current working capital but also leaves its authority active. Use
`revokeSession` or `revokeAll` when the user intends to remove on-chain authority.

Before authorization, the UI should display the exact root, delegate/executor, config, chain, token
address, action bits, scopes, time bounds, per-Atom and period limits, optional lifetime cap, and
expiry/revocation behavior. A natural-language prompt is explanatory input only; the displayed and
created `DelegationTerms` are the enforceable boundary.

## 9. Integration checklist

- Verify control before selecting a root; never use an application account ID as a root.
- Treat root rotation as prospective and surface old-root Atoms, sessions, and executor balances.
- Finish external funding before Atom creation; never map provider status to an ATP stage.
- Resolve the active config and approve its exact Vault, for no more than the intended amount by
  default.
- Keep wallet policy and ATP delegation as separate security layers.
- Treat Buyer and Seller sessions as separate authorities.
- Display every enforceable session bound before the root creates it.
- Distinguish scheduler pause, executor sweep, single-session revoke, and epoch-wide revoke.
- Never grant or imply delegated dispute/case authority.
- Keep vendor capabilities in dated, sourced, replaceable runbooks rather than protocol documents.
