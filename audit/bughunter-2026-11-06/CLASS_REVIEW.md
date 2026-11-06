# Bug-class sweep and rejected candidates

Companion to [README.md](README.md). Each row records what was searched, where, and why a
candidate was kept or rejected under the adapted 7-question gate. Line numbers refer to commit
`7e176ca766a9389bf4ae53604a00c6d2947ff4c5`.

## Ten web3-audit classes

| # | Class (skill) | ATP surface searched | Result |
|---|---|---|---|
| 1 | Accounting desync | `EscrowVault` `totalAccounted`/`totalFeeClaims`/`feeClaimsForRecipient`/active counters (L139–155, 196–202, 223–227, 298–300); `AssetRegistry` available/locked/entitled/consumed/burned (L173–183, 225–242); Core `activeAtomsForConfig` | No early-return path skips a paired update. `settle` decrements principal only and keeps fees accounted until `claimFee`; solvency is re-checked after transfers. Formal Vault queries: see `formal/atp-v24/timeout-requery`. |
| 2 | Access control / sibling modifiers | Every external mutator in the 16 modules; `*WithSession` siblings vs root siblings in Core; Vault/Asset/Delegation consumer gates | Siblings match: each session path routes through `_consumeDelegation`, each root path checks the exact root. Vault/Asset/Engine authenticate exact Core / snapshotted Engine, not roles. **BH-01** is a scope-semantics issue, not a missing modifier. |
| 3 | Incomplete path | Create↔cancel/expire, reserve↔settle, deposit↔settle↔claim, open↔consume | Every terminal route calls `_finalize` → Engine → Vault (+Asset when locked). Pending cancel/expiry unlocks only if `assetReserved`. **BH-02**: a fee snapshot accepted at admission can make every terminal route revert. |
| 4 | Off-by-one | `_requireBefore` (`>=` closes), `_requireAtOrAfter`, ACM `negotiationDeadline`/`awardEligibleAt`/`validUntil`, delegation `validUntil`, period index | Half-open boundaries are consistent with the specification and tested at T-1/T/T+1 (`testExecutionAndChallengeWindowsUseExactHalfOpenBoundaries`, composition replay). No issue. |
| 5 | Oracle / price | grep `latestRoundData`, `getPrice`, `slot0`, `getReserves`, TWAP | No oracle. Not applicable. |
| 6 | ERC-4626 | Vault share math | No share accounting; exact-amount escrow per Atom. Not applicable. |
| 7 | Reentrancy | All token transfers and ERC-1271 calls; `nonReentrant` coverage | Core, Vault, Engine, ACM, SessionExecutor are guarded; Core terminal effects precede downstream calls (L799–820); Vault effects precede transfers. AssetRegistry/DelegationManager have no external calls in mutators. ERC-1271 checks are `staticcall`. No issue. |
| 8 | Flash-loan manipulation | Balance-derived decisions | Only exact-delta checks and `balanceOf >= totalAccounted` solvency; donations increase excess only. No issue. |
| 9 | Signature replay | Intent EIP-712 (Core-bound domain, salt-derived atomId consumed once), root-eligibility, consensus, award, committee proof | Domains bind chain + verifying contract; consensus/award bind case nonce/genesis/config/policy/authority set/expiry and are consumed once (`CONSUMED`, Core `FINALIZED`). **BH-03** concerns *who* may sign (key vs contract), not replay. |
| 10 | Proxy / upgrade | grep `initialize`, `delegatecall`, EIP-1967 | Only `SessionExecutor` clones: implementation self-locks in its constructor; factory initializes atomically after `cloneDeterministic`. No issue. |

Extra classes from the 2026 notes in the skill: EIP-1153 (no `tload`/`tstore` in `src`), EIP-7702
(see BH-03 and rejected R-05), ERC-4337/paymaster (not present).

## Rejected candidates

| ID | Hypothesis | Why rejected |
|---|---|---|
| R-01 | `ArbitrationAwardAuthority` accepts a trailing byte (historic Halmos counterexample) | Production compares `keccak256(proof)` with re-encoding; the concrete replay rejects all 256 suffixes for three digests. Halmos result is a hash-abstraction artefact, already documented. |
| R-02 | `SessionExecutor.executeCreate` lets the operator call an arbitrary target | Selector is pinned to `createAndEscrowWithSession`, target is the immutable `core`, approval is to the config's Vault for exactly `grossValue`, reset to zero, and exact spend is checked. |
| R-03 | Executor front-running at the predicted clone address | `createExecutor` requires `msg.sender == sessionRoot` and the salt binds root/operator/token/userSalt; a third party cannot initialise another root's clone. |
| R-04 | Fee-claim griefing by a blocked fee recipient | Documented design: only that claim fails; finality and principal stand (THREAT_MODEL line 197). It does block `retireConfig`, also documented as drain behaviour. |
| R-05 | Root with EIP-7702 code skips eligibility | Opposite direction: a 7702 root with code must pass ERC-1271 eligibility; app docs (T-13) already record that such a root reverts. Liveness/UX, not loss. |
| R-06 | `ProtocolConfigRegistry.retireConfig` can retire the active config | Requires `SETTLE_ONLY`; active config is never `SETTLE_ONLY`. |
| R-07 | Delegation period budget doubles across a boundary | Documented fixed-period semantics (THREAT_MODEL line 201). |
| R-08 | Receipt `tokenURI` JSON injection via metadata URI | URI is never interpolated; only hex/decimal fields are emitted. |
| R-09 | Award relay by any caller lets a member act as second signer | Caller is not counted; `check_ArbitraryCallerHasNoImplicitVote` and unit tests cover it. |
| R-10 | Split rounding lets fees exceed escrow | Held fee floors on full escrow; seller fee floors on seller gross; buyer bears the remainder; F24-2 proves bounds over the full uint256 domain. |
| R-11 | `ResolutionManager` (legacy) can be configured | `protocolVersion()` returns `1.0.0-DEPRECATED`; `_requireModule` rejects it. |
| R-12 | Unused `IdentityValidator` library | Dead code, no call sites in `src`/`script`; informational only. |
