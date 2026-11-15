# Runtime verification of the Solana SDK, 12 November 2026

Recorded 12 November 2026 from the files of `Archiver-KA/ATP-Protocol-Solana` at commit `a81eb6f`
and from the CI run metadata of run `43227800679`. Non-normative. Counts are transcribed from
`sdk/typescript/evidence/runtime/sdk-runtime-evidence.txt`, `sdk/typescript/evidence/runtime/README.md`,
`sdk/typescript/docs/verification-gaps.md` and `audit/run-2026-11-11/sbf/`; this documentation work
did not execute anything.

> **Status.** Implementation candidate. The program is not deployed, has had no external audit and
> has no production approval. Nothing here is merged. The release verdict is unchanged, and no gate
> is closed by this page.

## What changed

Until 11 November, no SDK-built transaction had executed on the compiled program. The SDK has now
executed against the **compiled SBF program** on a real `solana-test-validator` (Agave 4.4.1)
through **real RPC**, in the gating CI job `sdk-runtime` of
`.github/workflows/verify.yml` (the job has no `continue-on-error`). It is a local single-node
validator, not a public cluster.

| Item | Value |
| --- | --- |
| Green run at the documented commit | `43227800679` at `a81eb6f`: jobs `sdk`, `sbf`, `host` and `sdk-runtime` all concluded success (read from the run metadata on GitHub). Its `sdk-runtime` evidence summary is identical to the transcribed one |
| Run the evidence file was transcribed from | `43226432970` (push) at `d48faf7`, job `sdk-runtime` id `131212567218`; the `pull_request` run `43226443099` of the same commit also passed 14/14 flows. `a81eb6f` differs from `d48faf7` only in documentation and evidence files (`git diff d48faf7 a81eb6f` touches no source, test or workflow file); both SDK fixes below are already in `d48faf7` |
| Validator | `solana-test-validator 4.4.1` (Agave), pinned release with a checked archive digest; `getVersion` = `solana-core 4.4.1`, feature-set `2681577653` |
| ATP program | `Fg6PaFpoGXkYsidMpWxTWqkZLh4wU2Z1QDcY9DH17Wv`, loaded with `--upgradeable-program` from the `sbf` job's `target/deploy/atp_solana.so`; upgrade authority is the fixture admin |
| Controller | the audit test controller, built in CI with `cargo-build-sbf --arch v0` (SHA-256 `49480ad3…9a9d`), loaded as SBF |
| SPL Token | the validator's built-in SPL Token program (real bytecode) |
| Injected genesis state | only controller-owned accounts (controller config and the approval, execution and case endpoint PDAs). Nothing owned by ATP or SPL Token |
| Transport | `@solana/web3.js` `Connection` over HTTP and WebSocket RPC to `127.0.0.1:8899`; no mock and no in-process bank |
| Result | **14 flows, 14 pass, 0 fail; 60 SDK transactions; largest 1,209 bytes; highest 132,411 compute units** |

## The 14 flows

As listed by the evidence (`FLOW PASS` lines):

1. Deployment verification: genesis, program, ProgramData hash and authority, with five negative
   cases (untrimmed file hash, wrong upgrade authority, immutable expected, wrong genesis, wrong
   domain).
2. A1 signing Buyer: create, accept, confirm (direct rent), `claim_fee` for two legs, `claim_receipt`.
3. A1 metadata: direct publish, oversize refusal, chunked buffer publish and close.
4. A2 relayed Buyer Ed25519: corrupted signature rejected, valid one accepted; prefund confirm;
   `init_entitlement` idempotent.
5. A3 `cancel_pending`; a stale write of a superseded cancel is a decoded revert.
6. Inventory: `create_asset`, `increase_inventory`, a reserved Atom with `EntitleBuyer`.
7. Delegation: root, session, vault deposit, delegated creation from the vault, withdraw, revoke,
   revoke-all.
8. A6 dispute route 1: `open_dispute` and `finalize_consensus` with two relayed Ed25519 proofs.
9. Aa7 mixed route 2 (Sinera approval and Buyer Ed25519) through the SBF controller (outer wrap).
10. Aa8 mixed route 3 (Sinera approval and Seller Ed25519) through the SBF controller (outer wrap).
11. A9 negotiation timeout to arbitration; `submit_filing`; `attest_filing` through the controller;
    route 1 in arbitration.
12. A10/A11 short-window timeouts: acceptance expiry and active (challenge) timeout.
13. A12 `propose_revision` then `accept_revision`.
14. Finalized-commitment reads (the default) after the run.

## Key measured values

| Measurement | Value |
| --- | --- |
| Relayed Ed25519 creation (`createAtom` with one native Ed25519 verifier) | 1,055 bytes, fee 10,000 lamports (flow 4) |
| Route 1, two-proof consensus (two relayed Ed25519 proofs) | 1,051 bytes; 108,056 CU in dispute negotiation; 105,596 CU in arbitration; fee 15,000 |
| Mixed routes 2 and 3 through the SBF controller, with prefund (`init_entitlement` + `finalize_consensus` wrapped) | 1,209 bytes of 1,232; 132,411 CU (route 2) and 132,409 CU (route 3); fee 20,000 |
| `attest_filing` by the Case endpoint through the controller | 377 bytes, 56,042 CU |
| `open_dispute` | 214 bytes, 89,791 CU |
| Direct rent, `confirm_completion` | the buyer paid 1,738,040 lamports = rent 1,733,040 + fee 5,000 |
| Prefund, `confirm_completion` | the funder paid 1,748,040 = rent 1,733,040 + fee 15,000; the ephemeral `rent_payer` held 0 lamports before and after |
| Prefund, mixed routes 2 and 3 | the funder paid 1,753,040 = rent 1,733,040 + fee 20,000 (the fee includes the Ed25519 precompile signature); ephemeral payer empty |
| `init_entitlement` on an existing Entitlement | fee only (5,000); data and lamports unchanged |
| Metadata | direct publish 616 bytes, 52,790 CU; a 1,420-byte URI is refused with `PACKET_TOO_LARGE`; the chunked buffer took 5 steps for 1,656 bytes |
| Size estimates | all 60 SDK `PreparedTransaction.size` estimates equalled the included transaction's size; `simulate` CU equalled the CU consumed on inclusion on every transaction |
| Payouts | route 1: seller received 4,750 = the SDK quote; cancel refund 10,000 = the SDK quote; fee claims 75 / 75 / 0 = the quote |

Decoded program errors observed from real logs: `Protocol (6005)` for a stale `accept_original`,
`NoClaim (6008)` for a second `claim_fee`, `Unauthorized (6001)` for `initialize` by a
non-authority. A corrupted Ed25519 signature is rejected by the validator's precompile with
`InstructionError[0, Custom(2)]` on simulate and at preflight, and no Atom is created.

## Deployment identity: the executable hash

The SDK's `programData.executableSha256` is the SHA-256 of the program binary **with trailing zero
bytes trimmed**. It is not the SHA-256 of the raw `.so` file. The evidence shows both for the same
build:

| Hash | Value |
| --- | --- |
| `sha256(atp_solana.so)`, raw file, 996,144 bytes | `dd2523df325359128782dc284e168cd5528dbee63492e5081a5d71519f7587b7` |
| SDK `executableSha256` (the file with its 15 trailing zero bytes trimmed); equals the on-chain ProgramData region with trailing zeros trimmed | `aef4cd89e2667b2b448528dd5045234012f8e11d05d05768c31fb7f07ba410d2` |

`file_sha256_equals_sdk_hash=false`. `read.verify()` rejects the raw file hash with
`DEPLOYMENT_MISMATCH`. **A deployment record must store the trimmed hash.** The trimmed value equals
what the `solana-verify` convention produces. A residual risk remains: an ELF whose real content
ends in zeros is indistinguishable from the same ELF without them, so the convention cannot detect
that case.

## Reproducible ELF, evidence now in the repository

The ELF hash `dd2523df…87b7` was identical across the five recorded runs (`43070212658` at `3b6f104`,
`43180270430` and `43180277286` at `cceb257`, `43226432970` and `43226443099` at `d48faf7`; push and
pull-request events). Since `cc49bee`, no commit changed `programs/` or `crates/`. This
reproducibility holds for the pinned toolchain only (`cargo-build-sbf 4.5.0`, platform-tools `v1.57`,
Rust `1.95.0`, Agave `v4.4.1`); any change to those inputs needs a rebuild and new evidence.

The SBF evidence block is now committed in the repository (`audit/run-2026-11-11/sbf/sbf-evidence.txt`
with a README), no longer only a CI artifact that expires after 30 days. Its recorded values include
the SBF campaign exit codes (all 0) and the highest campaign CU, 139,655 (`audit_two_proof`), which
differs slightly from the 136,655 recorded earlier for an identical ELF; the cause is not verified
(the harness uses random keys, so the PDA bump search may differ).

## SDK fixes found by the runtime work

1. **Program reverts at preflight are reported as reverts.** Previously, `asAtpError`
   (`src/errors.ts`) read web3.js `SendTransactionError.transactionError` as if it were a
   transaction error, never read the logs, and a preflight program revert came out of `write()` as
   `OUTCOME_UNKNOWN` with the ATP error lost. It now reads the wrapper's logs and its
   `custom program error: 0x…` message and returns `PROTOCOL_REVERT` with the decoded error.
   Covered by `test/errors.test.ts` (a real `SendTransactionError`) and flow 5.
2. **`prepare.attestFiling` now takes `{ feePayer, outer }` and refuses an off-curve actor without a
   controller.** The only valid actor for `attest_filing` is the Case endpoint, which `create_config`
   requires to be off-curve and program-owned, so it can never be the fee payer or sign directly; the
   old signature could not produce a signable transaction. The new fifth parameter is
   `payers: { feePayer?: PublicKey; outer?: OuterProgram }` (type `TransitionPayers`); a call without
   `outer` for an off-curve actor fails with `INVALID_INPUT`. Covered by `test/c5-disputes.test.ts`
   and flow 11. See the [API reference](api-reference.md).

## Still not verified

**Update 15 November.** `finalize_award` has since run on a validator: the Clock can be moved by
restarting the validator from a slot-warped snapshot, which the first row below says is not
possible. `REORG`, `STALE_BLOCK` and `OUTCOME_UNKNOWN` have also run, on a validator whose ledger is
rolled back below a confirmed transaction; competing forks and a broadcast dropped in transit have
not. The table is kept as written on 12 November; see the
[15 November record](award-runtime-2026-11-15.md). The other rows still stand.

These remain explicit gaps:

| Behaviour | Why |
| --- | --- |
| `finalize_award` (two committee proofs) | Eligible only 14 days after the negotiation deadline (`AWARD_DELAY`); the validator's Clock cannot be advanced. Vector-verified and covered in the ProgramTest campaigns (F1/F3), not on a validator |
| Exact deadline cut-offs and long timeouts through the SDK | Needs a controllable clock. Only 3-second windows ran |
| Delegate-performed `accept_original`, `propose_revision`, `accept_revision`, `confirm_completion` through a session via the SDK | Not in the suite; only delegated creation ran |
| Off-curve (PDA) commercial roots | Needs a controller that signs as a root; the audit controller signs only its endpoint PDAs |
| Reorgs (`REORG`, `STALE_BLOCK` on a real fork), dropped broadcasts (`OUTCOME_UNKNOWN`), log truncation | A single local validator neither forks nor drops transactions; mocked only. No ATP transaction approaches the log limit |
| Wallet adapters' `signTransaction` | Only the in-memory dev signer ran |
| Devnet or mainnet behaviour, priority fees, congestion | Local validator only |
| SPL Token and the controller as SBF bytecode **inside the ProgramTest audit harnesses** | There they are still native processors. The `sdk-runtime` job is where both ran as real bytecode |
| Token-2022, versioned (v0) transactions | Non-goals |

Also unchanged: the program is not deployed, there is no external audit, and no production approval
exists. A packet-budget limit also stands: mixed routes with prefund use 1,209 of 1,232 bytes, so no
compute-budget instruction fits.

## What this does not show

- It is not an audit, a deployment authorization or a statement about any cluster.
- The `docs/developer/examples` Solana files are still only type-checked; they themselves were not
  executed. The runtime evidence comes from the SDK's integration suite
  (`test/integration/runtime.test.ts`), not from those examples.
- Nothing is merged or published.

## SDK test count

The committed `sdk/typescript/evidence/verify.log` was written on 11 November (`npm run verify`,
Node 22.23.4: 211 tests passed, 1 skipped, 5 todo) and predates the two SDK fixes; it is not
regenerated at `a81eb6f`. The CI log of the `sdk` job of run `43227800679` prints `214 passed`,
`14 skipped` (228); the skipped tests are the runtime flows, which run only when
`ATP_SBF_PROGRAM` and `ATP_RPC_URL` are set (job `sdk-runtime`). That count comes from the CI log
and is not committed to the repository; see the repository's `verify.log` for the committed record.

Update: commit `6dbf6f2` regenerated `verify.log` on the fixed source; it records 214 passed and
14 skipped (228), matching the CI log. Statements elsewhere in these pages that describe the
committed log as dating from 11 November refer to the state before that commit.

## Sources

All under `Archiver-KA/ATP-Protocol-Solana` at `a81eb6f`:
`sdk/typescript/evidence/runtime/README.md`, `sdk/typescript/evidence/runtime/sdk-runtime-evidence.txt`,
`sdk/typescript/docs/verification-gaps.md`, `sdk/typescript/README.md`,
`audit/run-2026-11-11/README.md`, `audit/run-2026-11-11/sbf/README.md`,
`audit/run-2026-11-11/sbf/sbf-evidence.txt`, `.github/workflows/verify.yml` and
`sdk/typescript/src/{errors,lifecycle,client}.ts`.

Back to the [Solana SDK documentation](README.md) and the
[verification and implementation record](verification-and-implementation-record.md).
