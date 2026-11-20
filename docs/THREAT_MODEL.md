# ATP threat model

Status: implementation-stage threat model for protocol `2.5.0` / EIP-712 wire version `2.4.0`.
This document does not assert production readiness, formal correctness or independent audit
approval. Normative semantics are defined only by
[`ATP_PROTOCOL_SPECIFICATION.md`](ATP_PROTOCOL_SPECIFICATION.md); the source-linked implementation
map is [`ATP_PROTOCOL_STAGE_MACHINE.md`](ATP_PROTOCOL_STAGE_MACHINE.md).

This threat model owns security assumptions and residual risks only. It cannot redefine protocol
transitions or close a release gate; gate status is controlled by
[`ATP_RELEASE_SECURITY_GATES.md`](ATP_RELEASE_SECURITY_GATES.md).

Security, formal, deployment, fork and soak evidence predating the v2.4 changes is
historical and does not validate this model. The original v2.1 rewrite boundary remains in
[`formal/atp-candidate/STAGE_MACHINE_V2_SUPERSESSION.md`](../formal/atp-candidate/STAGE_MACHINE_V2_SUPERSESSION.md).

## ATP 2.5.0 Seller-funded SIN

| Threat | Control | Residual risk |
| --- | --- | --- |
| Compromised publisher or manipulated quote overcharges a Seller | Governance assigns the publisher to an exact reviewed pair. A positive, expiring ratio and the Seller's per-Atom SIN cap bound the debit. The Seller root can revoke or replace the election. | A publisher can choose a price within the cap or decline to publish. The cap is the Seller's maximum debit through the inclusive deadline. |
| Relay, delegate or replay spends SIN from another Atom | Only the snapshotted Seller root may write a standing election. The protocol binds it to the Atom and enforces single finality. Solana additionally binds the source token account and the Seller's canonical debit delegate. | A shared allowance can serve multiple elected Atoms. Earlier settlements can exhaust it and make later releases fall back to stablecoin. |
| SIN unavailability blocks ordinary release | The program checks the election, price, cap and spending power before debiting SIN. An unavailable or over-cap payment takes the 250 BPS stablecoin path. Solana prevents new or replacement elections once the Active challenge deadline is reached. Keepers can pass that source even after its token account closes. | After a payment branch is selected, a failed custody transfer or an inexact balance change rolls back the entire release. |
| SIN or stablecoin liabilities are mixed | Stablecoin payout and fee deductions conserve the escrow. Any additional SIN is funded by an exact debit and accounted against independent fixed-recipient claims. | SIN collection evidence proves funding of the claim. Treasury receipt requires a subsequent successful claim payment. |
| A disputed RELEASE charges an ordinary SIN fee | Settlement gates the optional SIN branch on Core's ordinary completion route rather than the outcome name. | Clients must read the committed route and actual fee token for reconciliation. |
| A non-canonical SIN asset stalls an elected Atom | The configured SIN asset MUST transfer exactly the requested amount and MUST NOT be pausable, freezable, blacklisting, fee-on-transfer, rebasing or hooked (Section 10.2.1). Solana `initialize` accepts only a legacy SPL Token mint with positive supply and no mint or freeze authority. The deployment's SIN token or mint is verified before token or publisher readiness is recorded. | A SIN asset that violates the constraint can fail the custody transfer after the SIN branch is selected and roll back the release. EVM does not verify the token implementation on chain. An affected EVM Atom becomes releasable without the Seller when its election or the pair's rate expires or governance removes the pair's rate publisher, and the Seller can revoke until settlement, dispute or finality. |
| Replacing a shared allowance causes an unintended stablecoin fallback | The ERC-20 allowance or SPL delegated amount is shared by all of a Seller's elected Atoms and is separate from each Atom's cap. Wallets and SDK callers raise it additively. The Solana SDK refuses an absolute amount below the current allowance or a different delegate unless `replace` is set. Insufficient allowance selects the fallback class, not a rollback. | `approve` and `Approve` replace the amount, so a caller that sets only the new Atom's need can leave another Atom without authority. That release pays the 250 BPS stablecoin fee instead of the discounted SIN fee, and the Seller loses the discount but no escrow. |
| Closing a Solana SIN election strands escrow or claims | `close_sin_fee` is Seller-root only. It requires a Finalized Atom, so escrow is already settled, and both SIN claim legs paid, so no SIN liability or claim counter remains. It sweeps residual vault balance to a Seller-owned SIN account, and `elect_sin_fee` rejects a Finalized Atom, so the election cannot be recreated. | The close returns the election and vault rent to the Seller. Direct SIN transfers to the vault create no claim and are returned to the Seller at close. |

## Scope and assumptions

In scope are `AtomCore`, intent/policy validation and receipt projection, `ArbitrationCaseManager`,
`ArbitrationAwardAuthority`, configuration,
ERC-20 escrow, asset accounting, settlement, delegation, timeout execution, receipts, SIN and
deployment handoff. Privy, MoonPay, frontends, indexers, keepers, bridges, document storage,
commercial-arbitration institutions, price discovery and fiat custody are external systems.

The model assumes:

- deployed bytecode, constructor arguments and role history will be independently matched to a
  frozen, reviewed manifest for the exact candidate;
- SIN and every admitted settlement token are reviewed before use; issuer pause, blacklist,
  seizure and upgrade powers remain external liveness/custody risks;
- Buyer and Seller roots protect their EOA/ERC-1271 authority according to their own security
  policies;
- roots admitted to `EITHER_ROOT` remain capable of producing valid protocol signatures. Creation
  now requires each root with runtime code to validate a separate ACM-context ERC-1271 eligibility
  proof before funding or delegated budget consumption. Construction/counterfactual addresses skip
  that check, and later wallet policy or refusal can still prevent consensus; the proof is not a
  perpetual cooperation guarantee (FL-01 residual from the
  [13 September fund-exit review](../../ATP-pre24/audit/ATP_V22_FUND_LOCK_AUDIT_2026-09-13.md));
- exact immutable/snapshotted caller checks preserve settlement independently of nominal roles;
  admission can still be paused or revoked for new obligations;

- each config binds one immutable `ArbitrationCaseManager` and one exact `AuthorityProfile`
  containing deployed, non-EIP-7702, nonzero and pairwise-distinct Sinera Approval, Sinera Execution
  and case-operation addresses plus the award-authority contract and committee commitment;
- an `EITHER_ROOT` Atom binds that exact profile hash, and its Buyer and Seller roots are
  nonzero, distinct from each other, all four profile addresses and all three committee members;
- the built-in `ArbitrationAwardAuthority` fixes three nonzero distinct member addresses and a
  threshold of two, without an admin, replacement or rotation API. Each member may be an EOA or
  ERC-1271 wallet. Two valid members can authorize an independent award from Tn + 14 days without
  Buyer/Seller signing again; that delegation of decision power was accepted through the original
  config/resolution-policy commitment;
- Registry interface, version and readback checks cannot prove arbitrary configured module code
  immutable, truthful or identical to the built-in implementation. A malicious module could report
  a committee while enforcing another policy. Exact deployed bytecode and constructor provenance
  therefore remain security assumptions, not conclusions from readback alone;
- contract code and distinct addresses do not prove Sinera ownership, organizational separation
  or independent beneficial control; Safe owners, threshold, modules, guard, implementation and
  fallback handler require separate admission and continuous monitoring;
- reconfiguration behind an unchanged ERC-1271/Safe address may change signature or execution
  validity for an existing case; the protocol freezes the address, not its internal controller set;
- party-appointed counsel and commercial arbitrators operate off-chain and receive no ATP role or
  vote from that status;
- both 5% and 15% fees remain accounted Vault liabilities until their fixed-recipient claims are
  paid. After receipt, the fee wallet retains these funds under Sinera's approved operational
  policy; ATP attributes payment but does not constrain an external wallet controller or implement
  onward disbursement/retention enforcement;
- hashes posted on-chain identify off-chain agreements, filings, proceedings and decision
  evidence, but ATP does not prove document content, legal validity, service, jurisdiction or
  institutional acceptance;
- block timestamps may vary within normal consensus bounds and are not wall-clock precision; and
- ATP imports no ORI/V3 state, authority, escrow, signature, case or session.

## Assets and security objectives

| Asset / control plane | Security objective |
|---|---|
| Escrowed SIN/stablecoins | No loss, duplicate payout, unauthorized recipient, stale economics or accounted-balance withdrawal |
| Held dispute fees | Exact snapshotted route-based deduction, protected fixed-recipient Vault claims, distinct claim/payment attribution, and externally controlled retention after wallet receipt |
| Seller inventory | No over-reservation, double settlement, invalid unit quantity or unauthorized issuance |
| Atom lifecycle | No replay, collision, skipped transition, post-final mutation or config substitution |
| Case procedure | An opener cannot choose economics; only a time-eligible consensus pair or committed award quorum may atomically consume a live case |
| Root authority | A payer, delegate, keeper, profile authority or off-chain representative cannot become a root or redirect refunds |
| Sinera authority separation | Approval is one vote; Execution is a mixed-route caller constraint; case authority can attest procedure metadata only |
| Award authority | No single member, caller, admin or procedural attestor can substitute for two distinct committed signatures; roots cannot veto an eligible quorum |
| Procedural evidence | Filing and proceeding hashes bind the exact case/profile context without exposing confidential documents |
| Delegated budget | No action, value, quantity, policy, period or lifetime limit bypass |
| Governance/configuration | Changes are prospective and cannot replace modules or profile addresses for an existing Atom |
| Finality projection | Receipt data faithfully projects Core/case terminal fields and cannot affect settlement |
| SIN supply | Fixed after construction; no hidden mint or ORI compatibility path |

## Trusted and semi-trusted actors

| Actor | Capability | Must not be able to |
|---|---|---|
| Default admin | Grant/revoke roles on AccessControl modules | Acquire an AtomCore outcome selector, mutate finalized Atoms or bypass immutable/snapshotted exact-caller checks merely by granting a role |
| Governance | Register/activate/retire configs, administer FeePolicy and exclusively unpause creation | Rewrite an Atom's config/profile snapshot or in-place treasury/vault binding |
| Pauser/token guardian | Pause new creation and disable an enabled stablecoin for future Atoms | Unpause, enable/re-enable a token or stop an existing Atom's settlement merely by disabling its token |
| Buyer root | Buyer lifecycle actions, one-party opening under `EITHER_ROOT`, filing and one decision signature | Act as Seller, substitute the profile or unilaterally choose disputed economics |
| Seller root | Seller lifecycle actions, one-party opening under `EITHER_ROOT`, filing and one decision signature | Act as Buyer, substitute the profile or unilaterally choose disputed economics |
| Sinera Approval Authority | Co-sign with exactly one root on a mixed route before Tn | Decide alone, keep a mixed route alive after Tn, replace a root signature or move custody |
| Sinera Execution Authority | Submit a mixed route through the exact configured contract before Tn | Count as a vote, submit without Sinera Approval plus one root, change signed economics or move custody directly |
| Case Authority | Attest a previously recorded root filing hash with a proceeding hash | Post as a root, sign as Sinera Approval, select economics, consume a case or move custody |
| Award committee member | Sign the exact typed award; two distinct committed members form quorum | Decide alone, treat transaction submission as approval, rotate the committee or move custody directly |
| Off-chain party representative | Produce advice or external-process evidence outside ATP | Gain an on-chain role, signature vote or custody capability by that status |
| Issuer | Create/increase Seller inventory through adapter paths | Reserve/settle inventory or mint SIN |
| Emergency controller | Withdraw only Vault balance above accounted escrow and unpaid fee claims | Withdraw accounted Atom escrow or unpaid fee obligations |
| External fee-wallet controller | Control the received held-fee balance under an operational policy still requiring release review | Gain Atom outcome authority, reopen finality, or redirect settled Buyer/Seller payouts through ATP |
| Delegate/executor operator | Exercise session-scoped commercial action bits | Acquire dispute opening, filing or signing power through a session, broaden scope, restore budget or redirect refund |
| Permissionless caller/keeper | Relay Buyer+Seller and eligible award packages, advance due phases, execute timeouts, claim receipts and pay fixed-recipient fee claims | Choose unsigned terms, redirect a fee claim, bypass timing/quorum or mixed-route caller checks, or gain custody |

There is no discretionary deployment-admin outcome resolver or automatic on-chain authority from
a party representative's external status. The three Sinera endpoints and independent award
authority/committee come from the manager attached to a config, not an arbitrary Atom field.
`AtomCore` has no AccessControl/admin/timeout role, and ACM's Core
authority is an immutable exact address rather than a revocable role.

## Source-level invariants under review

These are v2.4 proof obligations, not proof claims.

1. Atom ID binds chain, Core, authorizing Buyer root and salt; each ID is consumed once.
2. Creation writes Atom state and exact escrow atomically; asset reservation is atomic with
   activation.
3. Refund beneficiary is always the stored root Buyer, never payer, delegate, relayer or opener.
4. Only Core writes coarse Atom state, and `FINALIZED` is absorbing with immutable terminal
   fields.
5. Every Atom snapshots one config; config/profile rotation affects only later Atoms.
6. Party payouts plus fee obligations created at finalization conserve the escrow; asset disposition
   conserves the lock. Settlement occurs at most once, and each fee claim can be paid only once.
   Fee routes and recipients use immutable signed snapshots.
7. `DISABLED` cannot open a case. `EITHER_ROOT` can be opened only by an exact root while Core
   is `ACTIVE` and `executionDeadline <= now < challengeDeadline`; opening moves no value or
   asset.
8. Consensus and awards are impossible while Core is `ACTIVE`; a successful package requires a previously
   opened, live `DISPUTED` case.
9. Consensus accepts Buyer+Seller or, strictly before Tn, Sinera Approval+Buyer/Seller. From
   Tn + 14 days the independent-award path accepts exactly two distinct committed committee
   members. Required signatures are checked atomically over the same route-specific digest;
   neither partial approvals nor a caller's implicit consent are stored or counted.
10. Buyer+Seller may use any relayer. Core forwards its actual caller after read-only decision
    preflight; ACM checks exact Sinera Execution for mixed routes before signature callbacks.
11. The consensus digest binds the exact config, case nonce/genesis, route, decision, authority
    set, policy, evidence, context and strict expiry in the ACM's chain/deployment domain.
12. EOA packages are bearer authorizations until `validUntil` within their route's time window;
    mixed routes close at Tn even when advance is delayed. No stored reservation or
    cancellation changes canonical first-successful-transaction ordering.
13. Negotiation expiry may commit only `NEGOTIATION -> ARBITRATION`. Missing filing, case progression
    and timeouts never synthesize a monetary or asset decision.
14. Each root may record one immutable filing hash in stored `ARBITRATION`. Only the exact case
    authority may attest a recorded hash; this records metadata without changing phase or economics.
15. Core remains `DISPUTED` during every live case phase. Final `ARBITRATION` may
    persist indefinitely.
16. Buyer+Seller remains available in both live phases. An eligible valid award auto-advances
    stale NEGOTIATION storage; missing filing/attestation/advance cannot veto it. ACM `CONSUMED`, Core terminal
    effects, party payouts, fee-claim creation and asset disposition commit or revert together.
17. `executeTimeout` reports whether it finalized an Atom or merely advanced the sole due case
    transition.
18. Session delegation cannot acquire opening, filing, case-attestation, consensus-signing or
    award-signing authority. Relaying a fully authorized package is an independent public action.
19. Receipt minting remains outside settlement, is one-time/soulbound and projects the exact
    terminal route, caller and case trace.
20. Where an action has a paired timeout or phase-transition boundary, strict-before actions close
    at the same timestamp the paired operation becomes callable. Intent/signature expiry and the
    fixed `awardEligibleAt` milestone alone create no transition or signed decision.

21. Only Core's committed terminal route selects 500 BPS Buyer+Seller or 1500 BPS mixed Sinera/award disputed
    fees. No ordinary fee is added; total-fee rounding is applied to escrow once, Seller fee is
    floored from its gross, and Buyer bears the remainder. Both rates create claims payable only to
    the fee wallet; wallet receipt occurs only on successful claim payment.

## Threats, controls and residual risk

| Threat | Primary controls | Residual risk / required operation |
|---|---|---|
| Intent or package replay | v2.4 EIP-712 domain binds chain and verifier; digests bind all identity, case, policy and economic fields plus strict expiry | Fork/chain-ID policy, golden vectors and signer UX still require explicit review |
| A package appears to prove when it was signed | Digest helper requires an opened case and binds `caseGenesisHash` | A signer could precompute exact future inputs; ATP proves validity at execution, not signing time |
| Stale or conflicting EOA authorization executes | Explicit `validUntil`, terminal absorption and first-successful-transaction ordering | v2.4 has no package cancellation nonce or protocol TTL cap; signers must choose short expiries and monitor submission |
| Payer/delegate steals refund | Root-beneficiary validation and immutable escrow snapshot | Integrations must display payer separately from Buyer/refund beneficiary |
| Unilateral opener selects payout | Opening changes only procedure; economics require eligible consensus or an independently committed award quorum | A root can impose process delay/cost; it cannot veto a valid award after the preparation interval |
| Partial quorum is assembled over time | Both payloads are checked atomically; duplicate/unauthorized signer sets are rejected; no partial state exists | Root or profile-key compromise remains external |
| Sinera Approval alone controls an outcome | Before Tn mixed route needs Approval, one root and exact Execution; afterward mixed routes are closed | Compromise/collusion can authorize a mixed decision before Tn; committee control is a separate award trust boundary |
| One member or admin fabricates an award | Built-in authority has immutable 2-of-3 members, no admin override, no caller shortcut; proof rejects duplicates/outsiders | Compromise or collusion of two member addresses authorizes arbitrary protocol-valid economics; two addresses do not prove independent beneficial control |
| Early award or delayed keeper changes R-A rights | ACM enforces `now >= Tn + 14 days`; mixed routes enforce `now < Tn` against clock, not stored phase | Chain timestamp/inclusion assumptions remain; only Buyer+Seller can finalize during preparation |
| Filing/attestation withholds an award exit | Eligible award needs neither filing nor attestation and auto-advances stale phase | No metadata actor can veto it; unavailable quorum or failing token/asset settlement still can prevent finality |
| Wrong caller relays a mixed package | Core forwards actual caller; ACM enforces exact Execution before ERC-1271 signature callbacks, after read-only decision preflight | Censorship or unavailability of Execution can block mixed routes before Tn |
| Authority profile is substituted per Atom | Config commits manager/profile hash; policy must match it; manager snapshots exact actors | Governance can activate a malicious future config; release admission and prospective-change controls remain critical |
| Safe policy changes behind a frozen address | Profile stores contract addresses and ERC-1271 validity is checked at execution | Same-address owner/threshold/module/guard/implementation changes may affect live cases; continuous readback and incident policy are mandatory |
| Authority endpoint is a code-bearing EOA | ACM construction, config activation and creation reject code whose first three bytes are the EIP-7702 delegation designator; authorities are immutable per ACM | A genuine contract endpoint can still be a proxy or mutable policy wallet (existing residual); delegated EOAs cannot occupy any profile slot |
| Filing attestation is false | Only exact case authority can attest a nonzero hash already posted once by a root | ATP cannot validate document contents, service or external registration; case-authority integrity is trusted |
| Dispute never resolves | Buyer+Seller remains usable; a valid 2-of-3 award is permissionlessly relayable from Tn + 14 days without root cooperation | No unconditional liveness: unavailable/colluding committee plus absent Buyer+Seller agreement, censorship or token/asset failure can leave escrow locked indefinitely |
| Timeout is mistaken for payout | Disputed timeout can only call `advanceCase`; return value distinguishes progress from finality | Indexers and keepers must treat `(success=true, finalized=false)` as nonterminal |
| Stored phase is mistaken for time-effective phase | Explicit `advanceCase`; filing calls require stored `ARBITRATION` | Indexers must show a due-but-uncommitted transition separately |
| Arbitration module drains custody | ACM imports no custody interface; only exact Core can consume consensus/award and settlement validates conserved decisions | Malicious admitted ACM/award bytecode can fabricate authorization and induce Core to settle valid-shaped economics; code provenance is a required trust boundary |
| Outcome or case phase selects the wrong fee | Engine accepts the immutable Core route, validates route/outcome shape, and uses signed snapshotted 500/1500 BPS rates | Signer and integration UX must distinguish gross allocations from net payouts, including charged disputed refunds |
| Rounding loses value or adds ordinary fees to disputes | Total dispute fee is floored from escrow; Seller fee is floored from Seller gross; Buyer bears the remainder; exact Vault conservation includes held fee | Buyer may bear one extra smallest unit; arithmetic and extreme-value evidence must match the exact implementation |
| Holding treasury is redirected | Signed fee hash includes both rates and immutable nonzero, non-Vault treasury; claims pay only that snapshot and config rotation is prospective | A shared company/ecosystem treasury address is allowed; separate claim kinds/payment events do not guarantee separate wallet custody |
| Held funds are spent early or misallocated | Accounted Vault claims are protected from excess withdrawal; per-Atom claim events and `DisputeFeeHeld` on successful payment enable reconciliation | External wallet controllers can move received funds; ATP has no external-wallet retention lock, disbursement authority or unused-fee policy. These operations require release review |
| Holding-wallet token transfer fails | Finalization creates a fee claim without transferring to the holding wallet; a failed claim rolls back only its attempted payment and accounting changes | A blocked fee recipient can strand its claim, but cannot reverse committed Atom finality or party payouts. Issuer-wide pause, Vault/party blacklist or insolvency can still block principal transfers |
| Non-standard token breaks accounting/liveness | Admission states, exact deltas and post-transfer solvency | Pause/blacklist/rebase/upgrade risks can strand existing escrow; disabling blocks only new Atoms |
| Reentrancy during token or ERC-1271 calls | Reentrancy guards, pre-callback caller/shape checks, terminal effects before downstream settlement, atomic rollback and a local hostile-callback observer regression | Malicious dependencies can still deny service; frozen-suite, stateful and formal callback evidence must be evaluated under the canonical release gates |
| Double payout or asset disposition | Finalized/settled guards, exact conservation and transaction-wide rollback | Cross-module interleavings require regenerated stateful and formal evidence |
| Delegation escalation | Content-bound sessions, one-bit actions, exact policy scopes, budgets and epoch revocation; no dispute action bits | Fixed-period spend permits use on both sides of a boundary by design; UI must not call it sliding-window spend |
| Config rotation strands active state | Atom snapshot, settle-only drain and four independent liability counters | Governance must preserve old modules and authority contracts until complete drain |
| Contract roots can execute but cannot sign | Exact consensus requires root signatures; the independent award route does not require root re-signature | Runtime contracts prove present ACM-context capability only. Constructor/counterfactual and later-policy limitations remain; award provides a conditional exit, not proof of universal root compatibility |
| Settlement authority revoked after funding | Immutable/per-Atom caller checks prevent substitute callers; transaction-wide rollback preserves accounting | Settlement has no revocable role condition; arbitrary role holders remain rejected by exact caller checks. Admission revocation affects new obligations only (FL-02 implemented) |
| Ordinary fee recipient blocked by token issuer | Settlement records separate fee claims; claim failure rolls back only that leg | Only the fixed-recipient fee claim fails; principal settlement remains final. Buyer/Seller blacklist, issuer pause, seizure or insolvency can still block principal transfers (FL-03 residual) |
| Extra module-role holder exercises authority | Immutable Core checks and per-escrow/per-lock Engine snapshots | Operational exclusivity still requires complete event-derived allowlists |
| Receipt leaks or misstates procedure | Receipt stores commitments rather than documents and validates Core/case projection | Hash metadata and counterparties are public; indexers must not infer legal truth from a trace commitment |
| Old address set is mistaken for v2.4 | Version/domain/config-ID bump, extended fee snapshot/hash and settlement ABI, and documentation supersession | Consumers must namespace by chain/Core/config and reject historical manifests |

## Deployment and rotation safety

`DeployATP.s.sol` first deploys an immutable 2-of-3 award authority, then deploys
`ArbitrationCaseManager(core, approval, execution, caseAuthority, awardAuthority)`. Config binds
that manager and its `authorityProfileHash`. Activation checks the Core backlink, four non-delegated
contract endpoints, distinct addresses, authority version/quorum/member readback and
committee/profile hashes.

The candidate deployment inputs include admin, governance, pauser/token guardian, issuer and
emergency controllers, the three Sinera AuthorityProfile contracts, mandatory distinct nonzero
`ATP_AWARD_MEMBER_1`, `ATP_AWARD_MEMBER_2`, `ATP_AWARD_MEMBER_3`, treasury parameters including
mandatory `ATP_DISPUTE_FEE_TREASURY`, and
reviewed token parameters. None of those authorities is selectable through an Atom's signed
policy; `EITHER_ROOT` may reference only the active config's exact profile hash.

Deployment spans multiple transactions. Creation stays paused through handoff. Any partial,
miswired or mismatched address set must be marked `ABORTED`, receive no funds/traffic and never be
mixed with another stack. A fresh candidate must independently verify source/code hashes,
constructor arguments, module versions, config pointers, immutable backlinks, complete role-event
allowlists, treasury/vault bindings, token addresses, award-authority/member commitments and the
full wallet control policy of every contract endpoint/member before governance considers unpause.
The broadcaster cannot retain a committee seat through the deployment inputs. Address checks
still cannot rule out indirect control of a member wallet.

Config replacement is fresh deployment, not proxy upgrade. Old modules and authority-profile
contracts remain available in `SETTLE_ONLY` until Atom, escrow, asset-lock and unpaid-fee-claim counts are all zero.
This includes Atoms whose Core state remains `DISPUTED` for an unbounded period.

The [13 September 2026 fund-exit review](../../ATP-pre24/audit/ATP_V22_FUND_LOCK_AUDIT_2026-09-13.md)
records full-Core counterexamples and conditional exit regressions. The historical v2.2 baseline had unbounded FILING as well as ARBITRATION; v2.4 has two live stages
and only final ARBITRATION has no further time transition. These findings prevent interpreting conservation,
timeout availability or passing tests as an unconditional no-lock guarantee.

The BSC Testnet chain-97 stack and its readback artifacts predate v2.1. They are historical only,
must remain paused/unfunded and are not targets for upgrade or promotion.

## Verification priorities before production

- Freeze and review the normative v2.4 R-A decisions in
  [`ATP_PROTOCOL_SPECIFICATION.md`](ATP_PROTOCOL_SPECIFICATION.md), including dispute-only
  consensus/award timing, exact pairs/quorum/callers, bearer-signature lifetime, AuthorityProfile operations,
  unbounded disputed-case liveness, dispute-rate selection and rounding, held-fee wallet controls
  and disbursement policy, economic precision and Receipt trace meaning.
- Regenerate unit, integration, EOA/ERC-1271, exact-boundary, fuzz, invariant, cross-module rollback
  and adversarial interleaving tests from one frozen v2.4 commit.
- Regenerate static/symbolic analysis and source-linked Isabelle, MCMAS, private-prover,
  traceability, refinement/composition and bytecode/provenance evidence for the exact v2.4 source.
- Conduct independent human review of signature/caller separation, settlement arithmetic,
  non-standard tokens, deadline ownership, profile/Safe trust, deployment handoff and unbounded
  disputed-case liveness.
- Deploy a wholly fresh, creation-paused v2.4 public-testnet stack; independently verify its
  manifest, then run an authorized canary, persistent soak, config rotation/drain and incident
  rehearsal.

This threat model does not assign a live status to formal, independent-audit, deployment or
promotion gates. Historical pass counts and the old chain-97 readback cannot satisfy v2.4 evidence
requirements. The only current verdict and gate state are in
[`ATP_RELEASE_SECURITY_GATES.md`](ATP_RELEASE_SECURITY_GATES.md).

## v2.4 additional trust boundaries

- Unpaid fee claims remain protected Vault liabilities. Fee-wallet transfer success is independent
  from finality. Fixed beneficiaries can still be permanently blacklisted; claims do not create
  a governance redirect or escape from token-issuer controls.
- Contract-root admission proves ERC-1271 capability only for runtime code present then. A
  constructor caller or undeployed CREATE2 address is classified code-less; an all-root signed
  eligibility requirement would be a further UX/protocol change. Do not label FL-01 fully closed.
- Root metadata publication authenticates a root transaction, not physical assets, legal rights,
  token ownership, or asserted parent relationships. Buyer/Seller namespaces can disagree.
  Unknown URI schemes/content are untrusted and no settlement path fetches them.
- The offchain builder verifies readback/event consistency against the chosen Core and RPC at
  a canonical block hash. It is not a light client or independent chain-finality proof; deployment
  trust, chain confirmation policy and source-code provenance remain external requirements.
- Independent award is explicit authority granted to the committed 2-of-3 committee. The 14-day
  milestone only opens execution of a valid signed award; it does not manufacture signatures or
  guarantee payment. A signed offchain award has no reserved priority over Buyer+Seller finality.
- An ERC-1271 committee member may revoke a previously valid signature or change owners/threshold
  under its own wallet policy. The built-in authority freezes member addresses, not those policies.
  Two remaining usable members can still form quorum; fewer than two leaves only Buyer+Seller.
- ReceiptData retains 22 words and appends route ordinal 9. Core delegates case consistency reads
  to immutable stateless IntentValidator; this introduces no lifecycle writer or metadata call on
  settlement. Exact helper/Core/ACM bytecode and backlink checks must be covered by evidence.
