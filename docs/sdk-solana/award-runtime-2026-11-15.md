# CI toolchain pin and `finalize_award` on a validator, 15 November 2026

Recorded 15 November 2026 from `Archiver-KA/ATP-Protocol-Solana` at commit `41ea164` (pull request
#2, branch `fix/ci-rust-pin-award-runtime`, commits `8ae8cd3`, `03d1c59`, `027a5f9` and `41ea164`).
Two gaps recorded on earlier pages are closed, and three statements on earlier pages are corrected.
This page is non-normative; it changes no verdict and closes no release gate.

> **Status.** Implementation candidate. The program is not deployed, has had no external audit and
> has no production approval. The release verdict is unchanged.

## What was wrong

| Finding | Detail |
| --- | --- |
| CI on `main` was red | Run `43609499890` at `c0774b2` (14 November): jobs `host` and `sbf` failed, `sdk` passed, `sdk-runtime` was skipped. The last green run on `main` was `43231749320` at `3d778b4` |
| Cause | The workflow installed `dtolnay/rust-toolchain@stable`. From 12 November `stable` is Rust 1.100.0, which does not compile `solana-client 1.18.26`, a dev-dependency through `solana-program-test`. Commit `c0774b2` changed documentation only |
| `sourceCommit` lagged | [`documentation-verification.json`](documentation-verification.json) still named `a81eb6f` although the 14 November page was recorded at `3d778b4` with evidence at `c0774b2` |
| Rust version on the 14 November page | It says 1.99.0 was the `stable` release when the recorded CI runs executed. The CI logs print `rustc 1.99.1 (58cf8f9c3 2026-10-13)`. The local reproduction did use 1.99.0 |
| "Nothing is merged" | Stated on the [README](README.md) and on the 14 November page, although pull request #1 was merged on 12 November ([merge status](../developer/merge-status-2026-11-12.md)) |
| "The validator's Clock cannot be advanced" | Stated on the 12 November page as the reason `finalize_award` had not run. It has no time-travel RPC, but its Clock can be moved (below) |

## What changed in the Solana repository

The four commits change no Rust source, IDL, `Cargo.lock` or SDK source: `git diff a81eb6f 41ea164 --
sdk/typescript/src idl programs crates Cargo.lock` is empty (checked in the repository), so the IDL,
generated codec and golden-vector hashes on the [README](README.md) still hold.

- **Toolchain pin.** `rust-toolchain.toml` pins the host toolchain to 1.99.1, the release the
  recorded green runs used. Both Rust jobs install exactly that version, and a step fails the job
  if the workflow and the file differ. The SBF toolchain (Agave v4.4.1, platform-tools v1.57, SBF
  Rust 1.95.0) is unchanged.
- **Award stages.** `sdk/typescript/test/integration/runtime.test.ts` gains two stages
  (`ATP_AWARD_STAGE=open` and `finalize`); `scripts/sdk-runtime-award.sh`,
  `scripts/sdk-runtime-warp.sh` and `scripts/sdk-runtime-stop.sh` run them around a Clock warp as a
  new step of CI job `sdk-runtime`. The main suite is unchanged apart from its bootstrap moving into
  a function.

## How the Clock is moved

`finalize_award` is eligible `AWARD_DELAY` (14 days) after the negotiation deadline. The steps:

1. note the latest confirmed slot `S` and stop the validator;
2. `agave-ledger-tool create-snapshot S --warp-slot S+N` writes a snapshot `N` slots ahead;
3. remove the tower file, whose votes are not ancestors of the new root;
4. restart the validator on the same ledger.

The Clock sysvar is a stake-weighted estimate that extrapolates the last vote timestamp by the
genesis slot duration, so the bank at `S+N` carries a timestamp `N` slot durations later. Two limits
are enforced by the validator (Agave 4.4.1) and were found while building the script:

| Limit | What happens beyond it |
| --- | --- |
| `N` at most one epoch (432,000 slots by default) | The vote timestamps count as stale and the Clock does **not** move, although the slot does |
| `N` below the SlotHistory window (1,048,576 slots) | The validator refuses the snapshot on restart: `slot … was not found in slot history` |

At the default 0.4 s slot one warp gains at most 2 days. The award ledger is therefore created with
`--ticks-per-slot 480` (3 s slots), the only non-default parameter, and warped 430,000 slots:
+1,290,000 s, 14.93 days. The ELF, the controller, the fixture accounts and the launcher are those
of the main suite; nothing ATP-owned is injected or edited, and only public keys and Atom addresses
cross the restart. The main suite keeps the default parameters on its own ledger.

## Results

Local run on WSL2 Ubuntu 26.04 with `solana-test-validator 4.4.1` (feature-set `2681577653`) and
the ELFs of the recorded CI runs (ATP `dd2523df…87b7`, controller `49480ad3…9a9d`); the evidence
block is committed in the Solana repository at `audit/run-2026-11-15/award-evidence.txt`.
CI at 41ea164: runs 43683594099 (push) and 43683596153 (pull_request) passed all four jobs (host, sbf, sdk, sdk-runtime); in sdk-runtime the main suite passed 14/14 flows with 60 transactions and the award stages passed 2/2 and 3/3 flows with 13 SDK transactions after a Clock advance of 1,290,006 s. Runs 43681709801 (8ae8cd3) and 43682724395 (03d1c59) had failed in the warp on two limits of the hosted runner (open files, then 8,192 KiB of locked memory), both reproduced locally as an unprivileged user and fixed.

| Flow | Result |
| --- | --- |
| AW1, before the warp | Two Atoms created, accepted and disputed through the SDK with a 3 s negotiation window. One stays in Negotiation; the other is advanced to Arbitration by `execute_timeout`, with `submit_filing` and `attest_filing` through the controller. 9 SDK transactions |
| AW2, before the warp | The SDK refuses the award: `INVALID_INPUT Award not yet eligible at chain time`. The same instruction assembled by hand with two valid committee Ed25519 proofs, sent with preflight disabled, lands and reverts with `Custom(6005)` (`Protocol`); the Atom is unchanged |
| Warp | Snapshot slot 49 to slot 430,049; Clock `1794720574` to `1796010580`, **+1,290,006 s** |
| AW3, after the warp | `read.verify` still accepts the deployment (genesis hash, ProgramData hash and authority, registry, config). The Clock is about 80,400 s past `award_eligible_at` of both Atoms |
| AW4, after the warp | `finalize_award` from the Negotiation phase with two relayed committee Ed25519 proofs: **1,050 bytes, 135,100 CU**, events `AtomChanged` and `AtomSettled`. Route `DisputeArbitrationAward`, case `Consumed`, two trace steps (the award records the phase change). On-chain `award_proof_hash` and `decision_hash` equal the SDK's. Seller 5,100, Buyer 3,400, held dispute fee 1,500 of 10,000, equal to the SDK `quote`; the dispute fee leg was claimed |
| AW4, negatives | The SDK refuses one member twice and a committee member plus the Seller. Assembled by hand and landed, both revert with `Custom(6005)` and leave the Atom unchanged. A replay on the finalized Atom reverts with `Custom(6005)` |
| AW5, after the warp | `finalize_award` in Arbitration with one committee transaction signer plus one Ed25519 proof: **966 bytes, 105,105 CU**, one trace step. Seller 2,125, Buyer 6,375, held dispute fee 1,500 |

Totals: 5 of 5 flows, 13 SDK transactions and 4 hand-assembled ones. On every SDK transaction the
size estimate equalled the included size and the simulated compute equalled the consumed compute.
135,100 CU is now the highest compute measured through the SDK (previously 132,411 for the mixed
routes); it is within the 200,000 default.

Regression checks on the same working tree: the main runtime suite passed 14 of 14 flows with 60
transactions and an evidence block line-for-line identical to the committed CI evidence;
`npm run verify` passed 214 tests with 19 skipped (the five award flows are skipped outside the
award stages, as the 14 runtime flows already were); `check:package` passed. The three
[examples](../developer/examples/) were type-checked again against the SDK built at `41ea164`
(result in [documentation-verification.json](documentation-verification.json)).

## Limits of this evidence

- The Clock was moved by a ledger tool, not by 14 days of block production. After the warp it holds
  its warped value while wall-clock vote timestamps catch up; it never moves backwards.
- Eligibility was exercised about 22 hours past the boundary, not at `Tn + 14 days` exactly. The
  −1/0/+1 second cut-offs remain covered only by the ProgramTest campaigns (F1/F3).
- The program reports every model rejection as `Protocol (6005)`, so the reverts do not name their
  reason. "Too early" is shown indirectly: the same instruction shape settles after the warp.
- 3 s slots are not a cluster parameter. The program does not read the slot duration.
- A second configuration (one long epoch, 1.6 s slots, +800,000 slots) also passed 5 of 5 flows
  twice. It is not used because every validator start takes minutes with a long epoch.

## An SDK behaviour recorded on the way

A read issued in the instant its context slot is confirmed can receive no block for that slot, and
the SDK reports `RPC_ERROR` ("Block for observed slot unavailable"). It was seen once on the award
ledger, on a read directly after a hand-assembled transaction landed. The SDK does not retry; the
error is retryable. The award stages retry such reads and record each retry in the evidence (the
retained run has none). It is listed as residual risk 8 in `sdk/typescript/docs/verification-gaps.md`.

## Still open

Nothing below is closed by this page.

| Item | State | What closing it needs |
| --- | --- | --- |
| External security audit | Open | An independent party. No internal work substitutes for it |
| Production approval | Open | A decision of the release owner under the [release gates](../ATP_RELEASE_SECURITY_GATES.md); it depends on the external audit |
| Execution on devnet or mainnet | Open | A real program key (`declare_id!` and `Anchor.toml` change, so a new ELF and new evidence), a funded wallet supplied by the project owner, and decisions on the upgrade authority and initial governance. Mainnet also needs the two rows above |
| Real forks (`REORG`, `STALE_BLOCK`) and dropped broadcasts (`OUTCOME_UNKNOWN`) | Open; mocked only | A ledger-rollback scenario or a multi-validator cluster. Not written |
| Formal proof of the Solana port | Open | No model or proof exists for the Solana code. The models under [`formal/`](../../formal/) are for the EVM implementation |
| Exact deadline cut-offs through the SDK; delegate-performed transitions; off-curve roots; wallet adapters; congestion and priority fees | Open | As listed in the [verification and implementation record](verification-and-implementation-record.md#still-lacking-fixture-or-runtime) |
