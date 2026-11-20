# ATP Release, Security and Migration Gates

## ATP 2.5.0 candidate disposition

**Current candidate verdict:** `PRODUCTION_PROMOTION_BLOCKED`.

Seller-funded SIN in ordinary USDT/USDC release changes settlement, custody and fee claims.
Prior ATP 2.4.0 results below remain bound to their original source and deployment. They cannot
close a gate for ATP 2.5.0, including when a platform preserves its signed payload format.
G0–G4 and G6 are open for the 2.5.0 candidate. G5 and G7–G9 remain blocked pending the
candidate's formal linkage, deployment and operational evidence, and independent review.

Freeze the exact normative rules, publisher permissions, token addresses or mints, seller
authorization, arithmetic and fallback. Reproduce candidate ABI or IDL, hash vectors, build and
compiler artifacts. Verify per-token accounting and atomic rollback with live and expired rates,
revoked or inadequate funding, saturated arithmetic, concurrent release and claim attempts, and
every dispute route on both implementations. Verify exact candidate deployment and roles before
recording token or publisher readiness. That readback includes verifying that the exact deployed SIN
token or mint transfers exactly the requested amount and is not pausable, freezable, subject to
blacklisting, fee-on-transfer, rebasing or hooked, as Section 10.2.1 of the
[specification](ATP_PROTOCOL_SPECIFICATION.md) requires. The EVM registry does not verify the token
implementation on chain.

### Local verification, 19 November 2026

| Candidate | Executed checks |
| --- | --- |
| [EVM source and SDK](https://github.com/Archiver-KA/ATP-Protocol/tree/3e2a4345e5d62457365dc356649f4d9360606c21) | Solidity 0.8.24 production build and size check. The 42 focused settlement tests passed with default and CI settings. All 84 SDK unit tests, 16 Anvil integration tests and 24 Python metadata tests passed. |
| [Solana source and SDK](https://github.com/Archiver-KA/ATP-Protocol-Solana/tree/a9a4c3011d53c20e2276af9f39cf768f8a7b4ead) | Rust workspace recorded 72 passes and 3 ignored tests. The compiled SBF bank runs recorded 23 passes, including all three SIN settlement tests. SDK verification recorded 222 passes. The main SDK suite executed 15 flows and 71 transactions against a fresh local Agave 3.0.14 validator. Six separate award and ledger-reorg stage tests were skipped in this run. |

The local Solana program built with the pinned toolchain has SHA-256
`523dc5659646086ea2c6f78bf2fc0256462c9a2048929d5b669b2cde4c7185bf`.
*Superseded for the review-round source by `be29bb455648d411a76be373c8c01f1aa8ec982cfabe505bd0f237ba9b133d50`: see the mirror CI verification below.*
The pinned Agave 4.4.1 validator requires a host permitting `io_uring_setup`.
Both named GitHub Actions runs ended with `startup_failure` before any job was created.
The GitHub runner and pinned-validator RPC checks remain open.
See the [EVM workflow run](https://github.com/Archiver-KA/ATP-Protocol/actions/runs/44589763946)
and [Solana workflow run](https://github.com/Archiver-KA/ATP-Protocol-Solana/actions/runs/44589807463).

### Review-round local verification, 20 November 2026

This subsection records local runs on a Windows workstation after the 20 November review.
They are not CI runs. It is dated and bounded so that it can be amended without rewriting the
19 November record above. It changes no gate status and not the `PRODUCTION_PROMOTION_BLOCKED`
verdict.

| Candidate | Local run, not CI |
| --- | --- |
| EVM ATP-Protocol, local `9afda3a` | The 13 review-round commits after the PR head `3e2a434` are local and not published at the time of writing. `forge test` passed 418 tests in each of the default and `ci` profiles. SDK unit tests passed 106, Anvil integration tests 18, replay 8 of 8 and Python metadata tests 24 of 24. Runtime sizes are unchanged: AtomCore 24,480 B, EscrowVault 9,348 B, SettlementEngine 9,149 B and SettlementFeePolicy 4,238 B. Local Foundry is 1.5.1 while CI pins 1.7.1. The review coordinator, an automated agent and not a release approver, repeated every step of the SDK workflow on an LF checkout of `9afda3a` with the same results, including `forge build --sizes`, `forge fmt --check` and the provenance check that `424a97e` reproduces all 293 pinned sources. On Windows the replay, integration, package and Python comparison steps ran through a local preload that only redirects the `npm`, `python3`, `vitest` and directory-link calls; no test source was changed. The committed `.prettierrc.json` fails `prettier --check` when the shell passes dotfiles to the `*.json` pattern, which the Linux CI shell does not. |
| Solana ATP-Protocol-Solana, local `2b8605a` | The PR head is `a9a4c30`. `cargo test --workspace --locked` in native mode passed 77 tests with 0 failed and 3 ignored. SDK tests passed 227 with 21 skipped. The format check and IDL check passed. The review coordinator repeated these four checks on `2b8605a` with the same results. **Not run:** every SBF suite and the validator runtime suite, because this workstation has no SBF toolchain or validator. |
| MCP server, branch `chore/atp-2.5-fail-closed` at `4fce09e` | 1,076 tests passed, type check and schema check clean, repeated by the review coordinator. The server stays pinned to ATP 2.4.0 and fails closed on a 2.5.0 AtomCore. |

The program SHA-256 quoted above (`523dc565...c7185bf`) predates the review-round program
changes: the new `close_sin_fee` instruction, new error codes and `FeeResult::Overflow`. It is
not evidence for `2b8605a`. The mirror CI verification below records the program built from `2b8605a`.

Every workflow run on the 2.5 branches since 19 November ended in `startup_failure` with no
jobs. The canonical repositories therefore hold no CI evidence for any review-round commit; the mirror runs below are the only CI evidence. `evidence/package-check.json`
and the EVM replay manifest and logs committed in the implementation repositories are still the earlier files, because CI does not write back to a repository.

Review-round findings and dispositions:

| Platform | Finding | Disposition |
| --- | --- | --- |
| EVM | SIN collection ran as a side effect of a branch condition. | Made an explicit settlement step; runtime behaviour unchanged. |
| EVM | A failing SIN transfer could contradict the requirement to release without Seller participation. | Kept as a rollback, with a canonical-SIN constraint and deployment verification (specification Section 10.2.1). |
| EVM | Reported off-by-ceiling error in the overflow guard. | Exact bound proven by a boundary test; the claim was refuted and the guard is unchanged. |
| EVM | A further SIN approval could overwrite the shared allowance. | Fixed in the SDK: increase-or-revoke only, with a recorded basis. The SDK cannot stop a direct token call. |
| EVM | Deployment records did not bind the engine, fee policy and SIN token. | Added `engineFeePolicy` and `sinBinding` checks to deployment verification. |
| Solana | The Atom serialization bound below the election flag was unasserted. | Added an `InitSpace` assertion. |
| Solana | Conversion overflow was reported as an exceeded cap. | Added settlement result code 5, `Overflow`. |
| Solana | SIN settlement instructions were selected implicitly. | Replaced with an explicit settlement name map. |
| Solana | Election and vault rent could not be recovered. | Added the `close_sin_fee` lifecycle. |
| Solana | Close rejections shared a generic error. | Added distinct error codes `NotFinalized` and `SinFeeUnpaid`. |
| Solana | The SDK approval replaced the shared SPL delegated amount. | Fixed in the SDK with `SinFeeAllowance`. |

### Mirror CI verification, 20 November 2026

GitHub Actions did not start in the canonical repositories, so the same commits were pushed to
private mirror repositories under the `alphamatrix011-eng` account and the unchanged workflows
were run there. The commit identifiers are the ones recorded above. The run links resolve only
for accounts with access to the mirrors. This record changes no gate status and not the
`PRODUCTION_PROMOTION_BLOCKED` verdict: it is evidence from a mirror, the pull requests in the
canonical repositories are unchanged, and Gates G7 and G9 are untouched.

| Candidate | Commit | Workflow run | Result |
| --- | --- | --- | --- |
| EVM, `feat/optional-sin-sale-fee` | `9afda3a` | [44754973779](https://github.com/alphamatrix011-eng/ATP-Protocol/actions/runs/44754973779) | Success |
| EVM, `main` baseline | `ac22f16` | [44754979835](https://github.com/alphamatrix011-eng/ATP-Protocol/actions/runs/44754979835) | Success |
| Solana, `feat/optional-sin-sale-fee` | `2b8605a` | [44754615564](https://github.com/alphamatrix011-eng/ATP-Protocol-Solana/actions/runs/44754615564) | Success |
| Solana, `main` baseline | `fdba698` | [44754616795](https://github.com/alphamatrix011-eng/ATP-Protocol-Solana/actions/runs/44754616795) | Success |
| MCP server, `chore/atp-2.5-fail-closed` | `4fce09e` | [44754896646](https://github.com/alphamatrix011-eng/ATP-MCP-Server/actions/runs/44754896646) | Success |
| MCP server, `main` baseline | `0942d85` | [44754630917](https://github.com/alphamatrix011-eng/ATP-MCP-Server/actions/runs/44754630917) | Success |

EVM run for `9afda3a`, Foundry 1.7.1: the pinned build, `forge fmt --check`, `npm run verify`
with 106 unit tests, replay C0 to C7, 18 Anvil integration tests, the package check, the `ci`
profile `forge test` with 418 passed and 0 failed, and the Python metadata regression all passed.
Runtime sizes equal the local build: AtomCore 24,480 B, EscrowVault 9,348 B, SettlementEngine
9,149 B, SettlementFeePolicy 4,238 B and SIN 3,621 B. The provenance source-commit check was
skipped in this run because the workflow checkout is shallow; it has run only locally.

Solana run for `2b8605a`, Rust 1.99.1 and platform-tools v1.57:

- **Program artifact.** `atp_solana.so` has SHA-256
  `be29bb455648d411a76be373c8c01f1aa8ec982cfabe505bd0f237ba9b133d50`. The audit test controller
  `atp_audit_controller.so` has SHA-256
  `49480ad32469f5e0fa1a10c5e3040d0fd9a0910622d53bea22b8973d77da9a9d`.
- **SBF job.** Custody and delegation, the seller-paid SIN fee suite with 8 of 8 tests, the
  upgradeable-loader bootstrap and the six audit campaigns passed against the SBF program.
- **Host job.** `cargo fmt --check`, `cargo test --workspace --locked` with 77 passed and 3
  ignored, `cargo clippy` and the IDL export check passed.
- **SDK job.** `npm run verify` passed with 227 tests and 21 skipped, and the package check passed.
- **SDK runtime job.** Against a `solana-test-validator` loading the built program, the SDK suite
  passed 15 tests over RPC, the `finalize_award` stage after a clock warp passed, and the reorg
  stage passed.

Open after this run: the validator suite has no case for `closeSinFee` or for an
`additionalAllowance` approval, which are covered only by the program tests and the SDK tests that
need no validator.

## Retained ATP v2.4 baseline

**Protocol:** `2.4.0`  
**EIP-712 domain version:** `2.4.0`  
**Document role:** sole live authority for migration disposition, evidence labels, gate status and
production promotion  
**Recorded ATP 2.4.0 verdict:** `LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED`\
**Documentation reconciliation:** 2026-11-06; evidence through the 2026-11-06 formal continuation and internal bug hunt. Sections 5.6 and 5.7 describe the evidence disposition at that cutoff; this edit is not a promotion approval.

**Fund-exit baseline:** the 2026-09-13 review records historical contract-root admission and
operational freeze risks. v2.4 adds independent committee awards; passing executable checks does
not establish unconditional liveness. See Sections 5.3/5.5 and the
[dated baseline report](../../ATP-pre24/audit/ATP_V22_FUND_LOCK_AUDIT_2026-09-13.md).

## 1. Scope and trust hierarchy

This document answers one question: whether a particular ATP v2.4 source and deployment candidate
may be promoted. Other documents may describe protocol behavior or map requirements, but they must
link here instead of maintaining a second gate list or release verdict.

Trust is resolved by domain:

1. [`ATP_PROTOCOL_SPECIFICATION.md`](ATP_PROTOCOL_SPECIFICATION.md) is the sole normative source
   for intended protocol semantics.
2. A frozen source/dependency/ABI/hash manifest defines what the candidate implementation actually
   contains. Unfrozen working-tree tests are local implementation evidence only.
3. Reproduced compiler input/output and verified runtime bytecode define what an artifact or
   deployment executes.
4. This document defines whether the combined evidence is sufficient for release or promotion.
5. [`ATP_PROTOCOL_STAGE_MACHINE.md`](ATP_PROTOCOL_STAGE_MACHINE.md),
   [`CONFORMANCE_MATRIX.md`](CONFORMANCE_MATRIX.md) and `README.md` are derived explanation,
   traceability and navigation. They cannot close a gate.

If intended semantics, source, artifacts, deployment readback or derived documentation disagree,
the affected gate fails. A later gate cannot compensate for an earlier mismatch.

## 2. Migration and historical-evidence discipline

ATP v2.4 is a fresh deployment, not an upgrade or state migration. No earlier ATP/V3 contract,
address, storage, identifier, signature, escrow, asset lock, receipt, role, delegation, case or
session may be imported into a v2.4 stack. Earlier deployments and verification results are
historical inputs only and cannot close a v2.4 gate.

The v2.4 revision adds independent awards, immutable committee commitments, R-A timestamp route
cutoffs, award traces/provenance and new interfaces, and changes protocol/EIP-712 versions and
the config domain to `ATP_CONFIG_ID_V2_4`. All earlier v2.1/v2.2/v2.3 local pass counts,
compiler/size results, formal linkage, audit and deployment evidence are superseded for this
candidate. New local tests can establish only their recorded scope; no prior gate is inherited.
Historical artifact files retain their original cutoff and are not rewritten.

Every security-relevant earlier ATP/V3 test/property must receive one disposition in the release
traceability record:

| Disposition | Meaning |
|---|---|
| `PORTED` | The property remains applicable and has a v2.4 test or proof. |
| `REPLACED` | The old property is represented by a named v2.4 property with changed semantics. |
| `RETIRED` | The old behavior is intentionally absent; negative compatibility is checked where material. |
| `NOT_APPLICABLE` | The property is outside v2.4, with a recorded reason and reviewer. |

No item may disappear from the security trace without a disposition. This document extends the
existing historical-evidence boundary to v2.4. The original v2.1 rewrite supersession is recorded in
[`STAGE_MACHINE_V2_SUPERSESSION.md`](../formal/atp-candidate/STAGE_MACHINE_V2_SUPERSESSION.md).

## 3. Evidence labels and minimum record

Use the narrowest accurate label. Evidence classes are not interchangeable:

| Label | What it establishes |
|---|---|
| `IMPLEMENTED_LOCAL` | A behavior is present in the current local source. |
| `UNIT_TESTED` / `INTEGRATION_TESTED` | Named executable examples passed in the recorded scope. |
| `FUZZ_TESTED` / `INVARIANT_TESTED` | Generated or stateful campaigns passed with recorded parameters. |
| `STATICALLY_ANALYZED` / `SYMBOLICALLY_ANALYZED` | A named source or bytecode scope was analyzed and findings were triaged. |
| `MODEL_CHECKED` / `THEOREM_PROVED` | Named claims passed in an identified model or theory; this does not imply Solidity refinement. |
| `SOURCE_OR_BYTECODE_PROVED` | Named implementation-level rules passed with explicit assumptions and coverage. |
| `COMPILER_REPRODUCED` | Creation/runtime objects were reproduced from captured compiler inputs and settings. |
| `DEPLOYMENT_READBACK_VERIFIED` | On-chain code, configuration and authority state matched an approved manifest. |
| `CANARY_TESTED` / `SOAK_TESTED` | Named flows ran on the candidate deployment for a recorded duration and load. |
| `INDEPENDENTLY_AUDITED` | An independent reviewer assessed the frozen scope and verified remediation. |
| `PRODUCTION_APPROVED` | Every mandatory gate below is closed and accountable approvers accepted residual risk. |

Each evidence record must include the protocol version, source manifest or commit, dependencies,
compiler/settings where relevant, tool and version, exact command or procedure, UTC timestamp,
scope, parameters/counts, result, exclusions, artifact hashes, findings/waivers and reviewer. A raw
pass count without this binding is not release evidence.

Gate status vocabulary is `OPEN`, `LOCAL_PASS`, `PASS`, `FAIL`, `BLOCKED` or `NOT_APPLICABLE`.
Only evidence reproduced against the frozen release candidate can earn `PASS`.

## 4. Mandatory release gates

### G0 — Normative specification freeze

R-A and independent award authority were selected on 18 September 2026. Approve and hash the normative v2.4 protocol specification, state/phase machine, actors, public policy
presets, signature and caller routes, typed-data domains, accounting/rounding, deadline ownership,
Receipt projection, unbounded-dispute liveness and operational assumptions. Close every normative
contradiction affecting authority, funds, finality, privacy or ABI. The v2.4 fee revision must
explicitly freeze 500/1500 BPS route selection, whole-escrow fee rounding with Buyer remainder,
signed treasury/rates, and both fees' separate retention. Approve the operational fee-wallet
controller, arbitration evidence/disbursement conditions, final allocation and unused-fee policy,
including self-settlement without an arbitration decision. Freeze the 2-of-3 member set,
R-A cutoff at Tn, award eligibility at Tn + 14 days, permissionless relay and first-finality ordering. The candidate does not enforce those
external-wallet conditions on-chain.

**Status:** `OPEN`.

### G1 — Source, ABI and traceability freeze

Freeze production source and dependencies. Inventory every external mutating entry point, enum,
selector, event, error, typehash, policy/config/profile/case/decision/trace hash and contract
backlink. Map each approved requirement to source and tests, and prove superseded decision paths
and selectors are absent from the candidate.

**Status:** `OPEN`; current source mapping is local and not a frozen release manifest.

### G2 — Build, compiler configuration and runtime size

Formatting, lint and clean production build must pass with security-relevant warnings triaged. Pin
Solidity, EVM target, optimizer, IR, metadata and dependency settings. Every deployed runtime must
remain below the EIP-170 limit; the reviewer must assess headroom and deployment gas. No
unpublished project-specific runtime ceiling is part of this gate.

**Status:** `LOCAL_PASS`; fresh v2.4 format, high-severity lint and production-size checks pass.
All 16 module artifacts have current compiler-source metadata binding; Section 5.5 records runtime/initcode bounds.
Core has limited headroom. Later compiler and testnet evidence is recorded in Section 5.6; strict compiler-output differences and deployment review remain unresolved.

### G3 — Executable verification

From the frozen candidate, pass unit, integration, fuzz and stateful-invariant suites covering all
valid and invalid lifecycle/case transitions; `T-1/T/T+1` boundaries; both dispute presets; all
exact signature/caller coalitions; EOA and ERC-1271 behavior; replay and expiry; atomic rollback;
hostile callbacks/tokens; value and asset conservation; config drain; delegation isolation;
Receipt projection; and deployment smoke. The fee revision additionally requires every permitted
route/outcome/live-phase combination and rejection of forbidden combinations, disputed full refunds, small-unit and maximum-value rounding, no added
ordinary fees, signed fee-field tampering, zero/Vault/aliased treasury handling, config rotation,
claim creation/payment attribution, isolated fee-wallet failure and retry, principal-transfer rollback,
role-independent exits, fixed preparation deadlines, contract-root eligibility and metadata isolation.
R-A requires award quorum, replay/tamper/domain/expiry negatives, exact Tn/Tf boundaries, delayed
advance, no filing veto, both finalization races, award rollback and route-9 provenance. Critical-path tests may
not be skipped or flaky.

**Status:** `LOCAL_PASS`; all 15 default local executable lanes, metadata-builder Python tests and ABI-only
typechecking pass with captured logs and artifact/source binding as detailed in Section 5.5.
Later CI-strength evidence is recorded in Section 5.6. Its scope and frozen-candidate binding require review; this document edit does not certify a new test run.

### G4 — Security analysis and finding closure

Review custody, authority, signatures, replay, deadlines, callbacks/reentrancy, token behavior,
accounting, rounding, denial of service, configuration, emergency controls and operational trust.
Use suitable source-focused static and targeted symbolic techniques with complete manual triage.
Tool choice is capability-based: no individual tool name closes this gate, and any unavailable or
omitted capability requires a documented substitute or accepted limitation. No untriaged
Critical, High or Medium finding may remain.

**Status:** `OPEN` (reopened 2026-11-06). The 18 September Slither and manual review had complete
finding dispositions and no confirmed exploitable finding (Section 5.5). The 6 November internal
bug hunt (Section 5.7) confirmed one Medium and two Low findings with passing PoCs; the Medium
finding BH-01 is unresolved, so this gate's own rule is not met. An independent frozen-scope
security campaign also remains outstanding.

*Note, 20 November 2026.* The
[BH-01/02/03 closure record](../audit/bughunter-2026-11-06-closure/BH_CLOSURE_2026-11-11.md) of
11 November (see also the [SDK pin sync](sdk/pin-sync-2026-11-11.md)) records BH-01 as remediated
in implementation source at `ba2491a`, where admission binds `assetId` to
`assetIdFor(rootSeller, objectRef)`, with four regression tests that passed in CI run 43061521006.
Its 12 November addendum records the branch carrying those tests as merged to `main`. This is
internal remediation, not independent assurance. The record did not re-run the original proofs of
concept against the fixed source, is bound to the source it names rather than the 2.5.0 candidate,
and is not a gate decision. G4 stays `OPEN` pending the independent frozen-scope campaign and the
2.5.0 re-review.

The [v2.2 fund-exit review](../../ATP-pre24/audit/ATP_V22_FUND_LOCK_AUDIT_2026-09-13.md) is the historical
baseline. v2.4 implements FL-02 exact settlement callers, FL-03 fee claims, and FL-04 two-stage
progression. FL-01 proof checks apply to roots with runtime code at admission; constructor and
counterfactual roots, mutable signature policy, and token-issuer controls remain explicit limits.
No finding is independently closed merely by implementation. R-A now grants the previously
accepted immutable 2-of-3 committee independent award authority from Tn + 14 days; mixed routes
expire at Tn, while Buyer+Seller remains available until the first successful finalization.

### G5 — Formal verification and implementation linkage

Regenerate the v2.4 state/actor models and approved claims for finality, dispute gating, exact
coalitions/callers, replay, profile/config binding, no synthesized economics, Core/case atomicity,
value/asset conservation including held fees, fee-route authenticity, exact rounding, delegation
bounds, trace/Receipt agreement and conditional liveness.
Record assumptions, mutation evidence and model scope. Establish source-entrypoint traceability and
the approved refinement/composition link; abstract-model success alone does not prove Solidity.

**Status:** `BLOCKED`. Later v2.4 scoped formal evidence exists (Sections 5.6 and 5.7), but an award counterexample, three still-open Vault assertion queries and incomplete proof scope prevent closure. Every pre-v2.4 formal result remains historical, including any v2.1 result.

### G6 — Compiler and bytecode provenance

Capture exact standard-json compiler inputs and outputs, dependency/source hashes, settings,
creation bytecode, runtime bytecode, metadata treatment and constructor arguments. Reproduce the
selected artifacts and link the analyzed source to the exact deployable runtime. Explain every
mismatch rather than normalizing it away.

**Status:** `OPEN`. Later reproduction reports matching creation/runtime bytes for 16 modules, with strict JSON differences still requiring disposition; see Section 5.6.

### G7 — Fresh deployment and independent readback

Deploy only a fresh v2.4 stack, initially with creation paused. Independently verify chain, nonce,
addresses, constructor arguments, runtime code hashes, versions, active config, immutable
backlinks, fee/vault/treasury binding, token admission, four-contract AuthorityProfile and immutable 2-of-3 committee and every
role. Reconstruct role events and compare both positive and negative allowlists. For authority
contracts, verify implementation, owners, threshold, modules, guard and fallback handler. The
broadcaster must retain no authority. Supply mandatory `ATP_DISPUTE_FEE_TREASURY`; independently
verify its constructor/config/snapshot binding, nonzero/non-Vault address and control policy. No
actual treasury address or deployment approval is supplied by the local fee change.

**Status:** `BLOCKED`. A fresh chain-97 v2.4 deployment/readback is recorded on 2026-09-20; its existence does not establish approval or production readiness. See Section 5.6 for control and operational limitations.

### G8 — Canary, soak and operational readiness

On the exact readback-approved deployment, execute bounded canaries for both dispute presets, every
permitted consensus route, independent award, live case phase and rejected route/time combination,
completion, timeout/procedural advance, cancellation/refund,
delegated payer/root refund, Receipt claim and config drain. Reconcile escrow/assets/fees, then run
a monitored persistent soak plus authority-change monitoring and incident/partial-deployment
rehearsal. Reconcile both 5% and 15% held-fee receipts per Atom and token, and demonstrate the
approved external custody/disbursement process without treating a transfer event or case hash as
release authorization.

**Status:** `BLOCKED`; G7 is not closed and no completed canary/soak evidence is accepted here.

### G9 — Independent review and production promotion

An independent whole-protocol audit must cover the frozen source, artifacts, deployment and
operational assumptions; accepted findings must be remediated and the affected gates rerun.
Accountable technical, security and governance approvers must sign the exact manifest and residual
risk record. Only then may governance consider unpausing production creation.

**Status:** `BLOCKED` by G0–G8. Production is not approved.

## 5. Dated implementation evidence

### 5.1 Historical v2.2 local candidate - 12 September 2026

The local source implements route-selected, separately held fees and the v2.2 signature/ABI
boundary. No deployment or broadcast was performed for this change. The results below cover the
completed local working tree; the prior v2.1 results below are not its evidence.

| Check | Historical v2.2 result |
|---|---|
| Format | `forge fmt --check`: pass |
| High-severity lint | `forge lint --severity high`: pass |
| Production-size build | `forge build --sizes --skip test --skip script`: pass; Solidity 0.8.24, optimizer 500, via-IR, Cancun |
| Default unit/integration/fuzz suites | `forge test --summary`: 229/229 pass across 17 suites; 0 failed, 0 skipped; 512 runs per fuzz property |
| Default stateful invariants | Both pass at 256 runs x 128 depth (32,768 calls each), with zero handler reverts |
| Focused fee engine suite | 17/17 pass; both fee fuzz properties run 5,000 cases each |
| Focused settlement/config suite | 69/69 pass; `--match-path test/{settlement,config}/*.t.sol --fuzz-runs 5000` |
| Full CI-strength suite and stateful invariants | Not rerun at CI strength |
| Frozen compiler/bytecode/formal/audit/deployment evidence | Not regenerated; cannot close release gates |

The final suite includes all three dispute routes and outcomes, 5% self-settlement in Filing and
Arbitration, failed-fee-transfer rollback and retry, callback accounting, fee hash/consent checks,
separate held-fee event attribution, maximum-value arithmetic, and ordinary-fee regressions.

Local logs: [final default suite](../../ATP-pre24/.audit-tools/dispute-fee-tests-final.log),
[settlement/config suite](../../ATP-pre24/.audit-tools/dispute-fee-components.log),
[size build](../../ATP-pre24/.audit-tools/dispute-fee-sizes.log), [lint](../../ATP-pre24/.audit-tools/dispute-fee-lint.log),
and [format](../../ATP-pre24/.audit-tools/dispute-fee-format.log). These are working-tree execution records,
not a frozen source/compiler/artifact manifest or independent release approval.

Historical v2.2 runtime measurements:

| Contract | Runtime | Init | EIP-170 runtime margin |
|---|---:|---:|---:|
| `AtomCore` | 24,353 bytes | 24,695 bytes | 223 bytes |
| `ArbitrationCaseManager` | 12,853 bytes | 14,851 bytes | 11,723 bytes |
| `SettlementEngine` | 5,577 bytes | 6,492 bytes | 18,999 bytes |
| `EscrowVault` | 6,530 bytes | 6,937 bytes | 18,046 bytes |
| `SettlementFeePolicy` | 3,381 bytes | 4,565 bytes | 21,195 bytes |

`AtomCore` remains below the runtime limit with only 223 bytes of headroom. Future changes must
remeasure it. Build output contains existing naming/style notes and a checked-cast warning; the
separate high-severity lint command reports no findings. Toolchain: Foundry 1.5.1
(`b0a9dd9ceda36f63e2326ce530c10e6916f4b8a2`).

### 5.2 Historical v2.1 checkpoint - 20 August 2026 (superseded)

The following results describe the v2.1 source on 2026-08-20 in Asia/Saigon. They are retained only
as historical local evidence, were never bound to an approved frozen release manifest, and cannot
close any v2.2 gate.

| Check | Dated result |
|---|---|
| Format | `forge fmt --check`: pass |
| High-severity Forge lint | `forge lint --severity high`: pass |
| Production-size build | Solidity `0.8.24`, optimizer 500, via-IR, Cancun: pass |
| Forced default suite | 208/208 tests across 17 suites; 0 failed, 0 skipped |
| CI profile | 208/208 tests; 5,000 runs per fuzz test |
| Stateful invariants | Two asset invariants, each 1,000 runs × 500 depth = 500,000 calls; zero handler reverts |

Runtime-size output from `forge build --sizes --skip test --skip script`:

| Contract | Runtime | Init | EIP-170 runtime margin |
|---|---:|---:|---:|
| `AtomCore` | 23,590 bytes | 23,932 bytes | 986 bytes |
| `ArbitrationCaseManager` | 12,853 bytes | 14,851 bytes | 11,723 bytes |

These historical measurements are not the v2.2 runtime sizes or headroom. Current measurements
must be regenerated, then reproduced from the frozen candidate before G2 can become `PASS`.

### 5.3 Historical v2.2 fund-exit audit checkpoint - 13 September 2026

Production source is unchanged from Section 5.1. Eleven new liveness tests reproduce unavailable
root signatures, post-funding settlement-role revocation, and ordinary fee-recipient blacklist
failures, and verify healthy deadline exits, creation pause, token admission disabling and config
rotation/drain. Both new suites inherit one existing fixture test, adding thirteen test executions.

| Check | Result |
|---|---|
| Targeted new suites | 13/13 pass; eleven distinct new tests |
| Final default suite | 242/242 pass across 19 suites; zero failed/skipped; fuzz 512 runs |
| Default asset invariants | Both pass: 256 runs x 128 depth, 32,768 calls each, zero handler reverts |
| Format / high-severity lint | Both pass |
| Fresh Slither 0.11.6 | 64 raw results (8 High, 19 Medium, 26 Low, 11 Informational); all triaged, no additional confirmed detector vulnerability |
| Manual fund-exit findings | Three Medium integration/operational risks and one Informational design/scope mismatch; not remediated or release-accepted |

The [report](../../ATP-pre24/audit/ATP_V22_FUND_LOCK_AUDIT_2026-09-13.md) separates findings from conditional
exit evidence and historical audit limits. The [verification record](../../ATP-pre24/audit/results/v2.2-fund-lock-2026-09-13-verification.json)
contains UTC commands, tool versions, parameters and log hashes. The
[manifest](../../ATP-pre24/audit/results/v2.2-fund-lock-2026-09-13-manifest.json) binds production source,
dependencies and tests; its 30-file source-manifest SHA-256 is
`a2f90780ac9ce3c872e325c407f9aa7921117a3b31f7993cff6a2e2e72717b69`.
This remains local engineering evidence. No independent audit, formal refinement, CI-strength
campaign, compiler reproduction, fresh deployment or operational risk acceptance is implied.

### 5.4 Historical v2.3 implementation - 15 September 2026

**Disposition: local default checks pass; production promotion remains blocked.** The implementation
report is [ATP_V23_IMPLEMENTATION_REVIEW_VI.md](../../ATP-pre24/docs/ATP_V23_IMPLEMENTATION_REVIEW_VI.md).

| Check | Current v2.3 result |
|---|---|
| Solidity suites | 282/282 unique tests across 21 suites; zero failed/skipped; all 15 test folders covered |
| Fuzz properties | 512 runs each under the unchanged default profile |
| Stateful asset invariants | Both pass: 256 runs x 128 depth, 32,768 calls each, zero handler reverts |
| Local lifecycle soak | Both pass, including 32 mixed batches with resource and balance reconciliation after each batch; no live fork or deployed soak is claimed |
| Offchain metadata builder | 14/14 offline Python tests pass with real Ethereum Keccak and simulated pinned RPC readbacks |
| Format / high-severity lint | `forge fmt --check` and `forge lint --severity high`: pass |
| Production-size build | `forge build --sizes --skip test --skip script`: pass; Solidity 0.8.24, optimizer 500, via-IR, Cancun |

All test folders ran sequentially using `FOUNDRY_TEST=test/<folder>` and
`forge test --skip script --json`. This partitioning avoids the host memory failure encountered
with one all-suite compilation; compiler, fuzz and invariant settings were not reduced. Imported
duplicate suites are counted once by `(suite, test)`. The initial Core fuzz fixture and soak Yul
compilation failures were corrected in test code; both affected folders passed their final reruns.

The [verification record](../../ATP-pre24/audit/results/v2.3-implementation-2026-09-15-verification.json)
contains per-folder commands/results, raw log hashes, source/dependency/document hashes, compiled
artifact hashes and source-to-metadata hash checks. Logs include [Core](../../ATP-pre24/.audit-tools/v23-core.log),
[fund exits](../../ATP-pre24/.audit-tools/v23-liveness.log), [settlement](../../ATP-pre24/.audit-tools/v23-settlement.log),
[metadata](../../ATP-pre24/.audit-tools/v23-metadata.log), [Receipt](../../ATP-pre24/.audit-tools/v23-receipt.log),
[soak](../../ATP-pre24/.audit-tools/v23-soak.log), [Python](../../ATP-pre24/.audit-tools/v23-python.log),
[size build](../../ATP-pre24/.audit-tools/v23-sizes.log), [lint](../../ATP-pre24/.audit-tools/v23-lint.log) and
[format](../../ATP-pre24/.audit-tools/v23-fmt.log). These are local evidence, not independent compiler
reproduction or an approved frozen release manifest.

For dependency files stored as CRLF on Windows, compiler metadata matches their LF representation.
The record retains raw file SHA-256 plus raw/LF Keccak hashes and identifies each transformation.
Local build-info does not contain the standard-JSON compiler input, so this comparison does not
close G6. Run start timestamps were not captured; observed log modification times and evidence
assembly time are distinguished explicitly.

The 15 production modules have compiler metadata bound to current source. Many current test
artifacts contain only ABI/id after folder-specific compilation; the record marks their missing
compiler-source binding explicitly. Their successful execution logs and current source hashes
remain local evidence, without claiming complete test-artifact reproduction.

| Contract | Runtime | EIP-170 runtime margin |
|---|---:|---:|
| `AtomCore` | 24,499 bytes | 77 bytes |
| `ArbitrationCaseManager` | 14,630 bytes | 9,946 bytes |
| `EscrowVault` | 8,440 bytes | 16,136 bytes |
| `SettlementEngine` | 5,487 bytes | 19,089 bytes |
| `ATPMetadataRegistry` | 6,288 bytes | 18,288 bytes |
| `ATPReceipt` | 11,612 bytes | 12,964 bytes |

Core has only 77 bytes of runtime headroom. Every further source or compiler change must remeasure
the deployable artifact. Metadata-builder tests establish local consistency checks; they do not
certify a deployed Core, RWA supply or live chain.

The v2.2 242-test/fund-exit/static audit evidence above must not be attributed to changed v2.3
source. Formal proofs, independent frozen-scope security review, CI-strength verification and
fresh deployment/readback remain outstanding. No deployment or broadcast was performed.

### 5.5 Dated v2.4 R-A implementation snapshot - 18 September 2026

The user selected full R-A. The [implementation report](ATP_V24_RA_IMPLEMENTATION_REVIEW_VI.md)
records the authority model, signing format, fee handling and provenance. The fresh
[verification manifest](../audit/results/v2.4-ra-2026-09-18-verification.json) binds the completed default local checks to the current
source, dependencies, scripts, documentation, logs and archived compiler artifacts. Test/check
runs captured UTC start/end from `2026-09-18T03:41:21.667439+00:00` through `2026-09-18T05:13:46.438175+00:00`. The manifest separately
records its assembly time and tool versions observed at assembly.

| Local check | Recorded result |
|---|---|
| Solidity execution | 340 unique passing tests across 22 unique suites: 328 unit, 10 fuzz, 2 invariant |
| Execution coverage | All 15 `test/` directories, unfiltered within each directory; 341 observed test executions including imported duplicates |
| Default fuzz workload | 512 runs per fuzz test |
| Default invariant workload | 256 runs × depth 128, 32,768 calls per invariant test, zero reverting calls; `fail_on_revert = true` |
| Offchain metadata builder | 21 Python tests passed; captured unittest summary and log hash verified |
| ABI-only Solidity typecheck | 308 source units, zero errors; includes the two adapted peripheral harnesses, with no EVM execution or formal proof |
| Format, high-severity lint, production sizes | All commands exited zero; all 16 production modules satisfy the recorded runtime/initcode size bounds |

Each Solidity lane used `FOUNDRY_TEST=test/<lane>` and `forge test --skip script --json` under
the default profile. Counts deduplicate exact `(suite, test)` pairs; every repeated observation
is retained and checked. Local deployment and soak tests do not represent an onchain deployment
or live-chain campaign. The [runner](../.audit-tools/run_v24.py) and
[binder](../.audit-tools/bind_v24_evidence.py) are included in the tool manifest.

The two stateful properties cover AssetRegistry inventory conservation and open-lock/config-usage
agreement in [AssetConservationInvariant.t.sol](../test/invariant/AssetConservationInvariant.t.sol).
They are not a whole-protocol award/fund-exit proof; the award, fee and exit paths have the named
unit, integration and fuzz evidence recorded separately in the manifest.

The [lint diagnostic review](../audit/results/v2.4-ra-2026-09-18-lint-review.json) covers the one `incorrect-shift` warning in the
private test-only Base64 decoder: `(1 << bits) - 1` intentionally constructs a low-bit mask, with
residual widths 0/2/4/6. It is a false positive. Two compiler suggestions to restrict signing-test
helpers from `view` to `pure` are non-security notes. No production high-severity lint diagnostic
was emitted; exit zero is not being described as a warning-free run.

The first arbitration attempt exposed a test-only chain-ID fixture error. The fixture was
corrected to use `vm.getChainId()` and the full arbitration lane subsequently passed. The
[superseded log](../.audit-tools/v24-failed-attempts/v24-arbitration.log) and its run record remain
hash-bound under `historicalAttempts`; they do not enter the final pass count or represent an
unresolved source exploit.

Compiler settings remain Solidity 0.8.24, optimizer enabled with 500 runs, via-IR and Cancun.
All 16 production artifacts have verified compiler-source metadata. All 22 unique test suites have a selected archived artifact with verified compiler-source metadata.
Across 23 per-lane gzip captures, archive and decompressed artifact SHA-256
were verified; 23 captures contain full compiler metadata. Every available
metadata source hash matches current raw bytes or explicitly recorded CRLF-to-LF bytes;
111 distinct compiler sources are represented. The ABI-only typecheck additionally
binds every input source hash, settings and the reconstructed standard-JSON input hash. These
checks bind available evidence; they are not independent compiler reproduction.

| Production module | Runtime bytes | EIP-170 headroom bytes | Initcode bytes including static constructor arguments |
|---|---:|---:|---:|
| `AtomCore` | 24,480 | 96 | 24,900 |
| `IntentValidator` | 11,015 | 13,561 | 11,042 |
| `ProtocolConfigRegistry` | 8,647 | 15,929 | 9,559 |
| `ArbitrationCaseManager` | 17,891 | 6,685 | 21,711 |
| `ArbitrationAwardAuthority` | 2,376 | 22,200 | 2,970 |
| `EscrowVault` | 8,440 | 16,136 | 8,911 |
| `SettlementEngine` | 5,511 | 19,065 | 6,399 |
| `SettlementFeePolicy` | 3,381 | 21,195 | 4,789 |
| `AssetRegistry` | 5,745 | 18,831 | 6,398 |
| `DelegationManager` | 10,787 | 13,789 | 11,289 |
| `SessionExecutor` | 4,514 | 20,062 | 4,558 |
| `SessionExecutorFactory` | 2,247 | 22,329 | 7,224 |
| `ATPReceipt` | 12,049 | 12,527 | 13,352 |
| `ATPMetadataRegistry` | 6,288 | 18,288 | 6,528 |
| `TimeExecutor` | 1,458 | 23,118 | 1,679 |
| `SIN` | 3,621 | 20,955 | 5,837 |

Runtime is bounded by 24,576 bytes and initcode by 49,152 bytes. Core has only
96 bytes of runtime headroom; further source/compiler changes require a new
size review. Constructor values and deployed runtime were not verified onchain.

Fresh Slither 0.11.6 output and the
[local static/manual review](../audit/results/v2.4-ra-2026-09-18-static-review.md) are linked by the
[finding-by-finding triage](../audit/results/v2.4-ra-2026-09-18-slither-triage.json). There are 66 raw findings
(8 High, 16 Medium, 30 Low, 12 Informational); dispositions are 32 false positive; 20 accepted design; 2 accepted legacy behavior; 12 informational. Every raw finding has one matching triage entry;
zero remain untriaged and zero confirmed exploitable findings were identified in the reviewed
scope. These are local review dispositions, not independent audit certification or production
risk acceptance. Token controls, quorum cooperation, mutable ERC-1271 policies, root-admission
scope and arbitrary configured-module behavior remain explicit trust limits.

G2/G3/G4 are `LOCAL_PASS` only for the scope above. Independent frozen-scope audit, formal
recertification, CI-strength campaigns, independent compiler reproduction and fresh approved
deployment/readback remain outstanding. G0/G1/G5–G9 retain their existing status. Production
promotion remains blocked; no deployment or broadcast has occurred, and no earlier version's
test count or formal/audit conclusion is attributed to v2.4.

### 5.6 Evidence reconciliation — 27 September 2026

This is a documentation-only reconciliation of existing records, not an independent rerun,
onchain observation, new approval or whole-protocol assurance. Statements in Sections 5.1–5.5
retain their original snapshot dates; Section 5.5's “no deployment” and outstanding-campaign
statements describe 18 September and must not be read as current inventory.

| Evidence | Recorded result | Disposition / remaining boundary |
|---|---|---|
| [Later audit/evidence index](https://drive.google.com/file/d/1y6XpPUuqTz0qeseyMLCbchQ3s5b_ZcuN/view) — CI | 10 fuzz lanes at 5,000 runs each; two asset invariants at 1,000 × 500 | Recorded scoped evidence; verify exact source/artifact binding before gate closure. No fresh run in this reconciliation. |
| Same index — formal | Scoped passes; award counterexample and Vault timeouts | Partial evidence only. G5 remains BLOCKED; no whole-Solidity proof inferred. |
| Same index — compiler | Creation and runtime bytes reproduced for 16 modules | Strict JSON differences (ABI ordering / empty immutable maps) remain to be explained and approved. G6 remains OPEN. |
| [20 September deployment/readback record](https://drive.google.com/file/d/1s4nwtgjsoOi6fmiJ_y8RJbpN9XuNeUNI/view) | Fresh chain 97 stack; 45 transactions, 19 runtime checks, 505 state checks and 177 role checks; creation paused | Testnet evidence exists. G7 remains BLOCKED pending accepted review and control disposition. Three authority wallets share one effective owner/controller; wallet count is not independent control. |
| Operational readiness | No completed canary/soak accepted; test mock stablecoins | G8 remains BLOCKED. No production-asset or operational-readiness inference. |
| Independent assurance / promotion | No external-firm whole-protocol certification established by these records | G9 remains BLOCKED. No unpause or broadcast authorized by this documentation change. |

Gate labels are unchanged: G0 OPEN; G1 OPEN; G2/G3/G4 LOCAL_PASS; G5 BLOCKED;
G6 OPEN; G7/G8/G9 BLOCKED. The sole live verdict remains
`LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED`. (Superseded for G4 by Section 5.7.)

### 5.7 Formal continuation and internal bug hunt — 6 November 2026

Source: implementation commit `7e176ca766a9389bf4ae53604a00c6d2947ff4c5`; all 34 production
`src` files were hash-identical before and after every run below. No source was changed.

| Evidence | Recorded result | Disposition / remaining boundary |
|---|---|---|
| [Vault `TwoAtomSharedLiabilityIsolation` source-import run](../formal/atp-v24/toolchain/halmos/runs/20260920T141712110009Z-vault/worker-status.json) (prepared 20 Sep, executed 6 Nov) | Halmos `[TIMEOUT]`: 88 paths, 24 normal, 0 blocked, 3 unknown queries, no counterexample, 1,698 s, no wall timeout; normal-path SAT witness present | Runner status `INCOMPLETE_OR_FAILED` retained unchanged. |
| [Retained timeout re-decision](../formal/atp-v24/timeout-requery/README.md) | 16 retained unknown Vault assertion queries resubmitted unchanged to pinned Yices 2.6.4 / Z3 4.12.6: 13 `unsat`, 0 `sat`, 3 open after 900 s per solver | Scoped to Halmos's recorded symbolic model. Does not relabel either Halmos run, repeat path exploration or cover non-exact tokens. |
| [Internal bug hunt (Claude-BugHunter web3-audit method)](../audit/bughunter-2026-11-06/README.md) | 10 bug classes swept; 3 confirmed findings with 5/5 passing Foundry PoCs; 12 candidates rejected with reasons | BH-01 **Medium** (Seller `objectScope` does not bind inventory), BH-02 Low (fee-snapshot admission/settlement mismatch), BH-03 Low (code-length authority check vs EIP-7702 EOAs). Not independent assurance. |

Gate labels after this section: G0 OPEN; G1 OPEN; G2/G3 LOCAL_PASS; **G4 OPEN** (BH-01 unresolved);
G5 BLOCKED; G6 OPEN; G7/G8/G9 BLOCKED. The verdict remains
`LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED`; local checks now pass only for G2/G3.
Fixing BH-01..03 is a semantic source change and will reopen every affected downstream gate.

*Note, 20 November 2026.* BH-01 is no longer unresolved in source: see the dated note under G4 and
the [closure record](../audit/bughunter-2026-11-06-closure/BH_CLOSURE_2026-11-11.md). That record
is internal remediation only, so the G4 label above is unchanged.

## 6. Promotion rule

`LOCAL_PASS` never implies production readiness. Promotion requires G0 through G9 to read `PASS`
for one exact manifest, with no unresolved cross-document or source/artifact/deployment mismatch.
Any semantic source change reopens every affected downstream gate. Any deployment mismatch aborts
that address set; modules from separate attempts must never be combined.
