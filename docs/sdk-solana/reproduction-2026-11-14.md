# Local reproduction of the CI pipeline, 14 November 2026

Recorded 14 November 2026. The entire gating pipeline of `Archiver-KA/ATP-Protocol-Solana`
(`.github/workflows/verify.yml`, jobs `host`, `sbf`, `sdk` and `sdk-runtime`) was executed
**outside GitHub Actions** on a local machine (Windows host, WSL2 Ubuntu 26.04, x86_64) at
commit `3d778b4`, the tip of `main`. Every artifact and counter matches the CI evidence already
recorded in this documentation set; the only differing values are the two per-run random ones
that were documented earlier. This page is non-normative; the run changed no verdict and closed
no gate.

> **Status.** Implementation candidate. The program is not deployed, has had no external audit and
> has no production approval. Nothing here is merged. The release verdict is unchanged, and no gate
> is closed by this page.

## Why this run exists

The earlier Solana records ([runtime verification](runtime-verification-2026-11-12.md),
[verification and implementation record](verification-and-implementation-record.md)) were
transcribed from CI logs. This run re-executes everything from source on a separate machine to
confirm that the committed evidence reproduces: the two SBF ELFs are byte-identical, the audit
campaign counters are identical (the fuzz campaigns use fixed seeds), and the SDK runtime summary
is identical.

## Environment

| Item | Value |
| --- | --- |
| Repository | `Archiver-KA/ATP-Protocol-Solana` cloned at commit `3d778b4` into the CI path `/home/runner/work/ATP-Solana/ATP-Solana` (the CI path is replicated because release ELFs can embed build paths) |
| Host | Windows host, WSL2 **Ubuntu 26.04** (x86_64), `HOME=/home/runner`, 8 cores, ~3.8 GiB RAM |
| Rust (host jobs) | rustup **1.99.0**, pinned as the directory override. 1.99.0 is the stable release current when the recorded CI runs executed (10–11 November). Today's stable **1.100.0 no longer compiles `solana-client 1.18.26`** because of a Rust type-inference change (issue #148922), so the pin is required for reproduction. 1.100.0 remains installed as the default toolchain |
| SBF toolchain | Official Agave **v4.4.1** archive, SHA-256 `5b0f0fc7e4eed…c3941` (matches the workflow pin): `cargo-build-sbf 4.5.0`, platform-tools **v1.57**, SBF Rust **1.95.0** |
| Node | **v22.16.0**, npm 10.9.2, `npm ci` from the committed lockfile |
| Networking | The WSL guest had intermittent DNS/GitHub stalls; the large downloads (Agave, platform-tools, Node) were fetched on the Windows host and shared via `/mnt/c`, and rustup/npm used retry loops. This does not affect any result |

## Results per job

| Job | Result |
| --- | --- |
| `host` | `cargo fmt --all -- --check` clean; `cargo test --workspace --locked` **68 passed, 0 failed** (3 ignored tests require SBF/SPL ELFs and run in the `sbf` job); clippy exit 0 with the retained advisory idiom/signature warnings; IDL exporter tests 6/6; `export-idl.py --check` verified the committed IDL against freshly compiled Anchor macros |
| `sbf` | ATP ELF `dd2523df…87b7` (996,144 bytes), **byte-identical** to the five recorded CI runs; custody and delegation 4/4 and the upgradeable-loader bootstrap 1/1 against the ELF; six audit campaign targets with every transaction counter identical to CI (audit_ix 201/154/53/58, accepted/denied counts identical, F5/F7 `oracle_mismatches=0` with every bank property counter byte-identical); controller ELF `49480ad3…a9d` (28,192 bytes), **byte-identical** |
| `sdk` | `npm run verify` **214 passed, 14 skipped** — the same count CI recorded at `a81eb6f`; `check:package` passed (tarball, isolated ESM consumer, browser bundle) |
| `sdk-runtime` | Real `solana-test-validator 4.4.1` (feature-set `2681577653`); **14/14 flows, 60 SDK transactions, largest 1,209 bytes, highest 132,411 CU** — the evidence summary is identical to CI. The genesis admin key differs per run (below) |

## Identical artifacts and counters

- `target/deploy/atp_solana.so`: SHA-256 `dd2523df325359128782dc284e168cd5528dbee63492e5081a5d71519f7587b7`,
  996,144 bytes — equal to every CI run recorded in `audit/run-2026-11-11/sbf/`.
- `target/deploy/atp_audit_controller.so`: SHA-256
  `49480ad32469f5e0fa1a10c5e3040d0fd9a0910622d53bea22b8973d77da9a9d`, 28,192 bytes — equal to the CI
  `controller_elf` line.
- SDK runtime summary: `SUMMARY flows=14 pass=14 fail=0 sdk_txs=60 max_bytes=1209 max_cu=132411`
  — identical to CI, including the trimmed ProgramData executable hash `aef4cd89…10d2` and every
  measured rent/fee/packet number.
- Audit fuzz bank counters (F5: 8 sequences, 2,400 steps, 2,114 transactions, 881 accepted,
  1,517 expected denials; F7: 2,000 steps, 1,783 transactions, 814 accepted, 1,186 expected
  denials) — identical, `oracle_mismatches=0`.

## The two per-run random values

| Value | Local run | Recorded CI | Why |
| --- | --- | --- | --- |
| Audit `max_cu` (two_proof / rollback / rent_payer) | 130,655 / 134,979 / 114,882 | 139,655 / 131,979 / 123,882 | PDA bump retries with random `Keypair::new()`; documented in `audit/run-2026-11-11/sbf/README.md`. All values stay below the 200,000 default budget |
| SDK runtime genesis admin key | `8UBnQJqw…` | `BHkCM9Qs…` | The fixture generates a fresh admin keypair per run; the program id, controller id and every measured value are unchanged |

## Retained evidence

The Solana repository commit `c0774b2` ("docs: record local reproduction of the CI pipeline on
14 November") adds `audit/run-2026-11-14/`: the reproduction record, the SBF evidence block, the
SDK runtime evidence block, and the host/sdk job summaries. Full logs remain in the untracked
`target/` directory.

This reproduction is not new testing and does not change the release posture: the program is not
deployed, has had no external audit and has no production approval. See
[verification and implementation record](verification-and-implementation-record.md) for the
remaining gaps.

## Corrections, 15 November 2026

The text above is kept as written on 14 November. Two statements in it were not accurate:

- **Rust version of the recorded CI runs.** The environment table says 1.99.0 was the stable
  release when the recorded CI runs executed. The CI logs print
  `rustc 1.99.1 (58cf8f9c3 2026-10-13)`: CI ran 1.99.1. This reproduction did run 1.99.0, as
  stated. Both compile the workspace.
- **"Nothing here is merged."** Pull request #1 of the Solana repository was merged on 12 November
  ([merge status](../developer/merge-status-2026-11-12.md)); commit `3d778b4`, at which this run was
  made, is that merge commit on `main`.

At the time of this run CI on `main` was red at the evidence commit `c0774b2` (run `43609499890`),
because `stable` had moved to Rust 1.100.0. The pin that fixes it is described in the
[15 November record](award-runtime-2026-11-15.md).
