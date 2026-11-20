# ATP Solana TypeScript SDK

For the ATP 2.5.0 candidate, see [seller-paid SIN in the API reference](api-reference.md#atp-250-candidate-seller-paid-sin).
The candidate SDK source reviewed on 20 November 2026 is `2b8605a` of the Solana repository,
which is local and not published. The version table, pins and verification record below describe
the ATP 2.4.0 SDK at its recorded commits. They have not been re-run for the 2.5.0 candidate;
see the [release gates](../ATP_RELEASE_SECURITY_GATES.md) for what was run locally for 2.5.0.

English documentation for the **0.1.0 Solana SDK candidate targeting ATP Protocol 2.4.0**.
This documentation describes the implementation and its verified scope. It is
non-normative integration guidance.

> **Status: implementation candidate. The Solana program is not deployed, has had no external
> audit and has no production approval.** The program and SDK are on `main` of
> `Archiver-KA/ATP-Protocol-Solana` since 12 November
> ([merge status](../developer/merge-status-2026-11-12.md)); nothing is published. Since 12 November
> the SDK **has executed against the compiled SBF program** on a local `solana-test-validator`
> (Agave 4.4.1) through real RPC, in the gating CI job `sdk-runtime` (14 flows, 60 transactions; see
> [runtime verification](runtime-verification-2026-11-12.md)). Since 15 November `finalize_award`
> has also run there, after a Clock warp, and a rollback of the validator's ledger has exercised
> `REORG`, `STALE_BLOCK` and `OUTCOME_UNKNOWN`
> ([15 November record](award-runtime-2026-11-15.md)). The SDK has **not** run on devnet, mainnet,
> a multi-validator cluster or any public cluster, and exact deadline cut-offs, delegate-performed
> transitions, off-curve roots and wallet adapters are still unverified. The Rust program
> campaigns of 11 November ran in the native processor and as SBF bytecode in ProgramTest. See the
> [verification and implementation record](verification-and-implementation-record.md) for the
> campaigns and the table of what still lacks a fixture or runtime.

## Version and authority

| Item | Pinned reference |
| --- | --- |
| SDK package | `@sinera/atp-solana-sdk` 0.1.0 (not published to npm; built from the repository) |
| Source repository | `Archiver-KA/ATP-Protocol-Solana`, documented at commit `fdba698` (`sdk/typescript`). The SDK source is the one documented at `a81eb6f` on 12 November: `git diff a81eb6f fdba698 -- sdk/typescript/src` is empty (checked in the repository). The 11 November pages were recorded at `cc49bee` and are updated where noted |
| Program source commit (`provenance.json`) | `91d1711bedaf3ae78a6cf2bd2cca7c3cbd6028e1`: the last commit that touched `idl/`, `programs/atp-solana/src` or `crates/`. `git log cc49bee..fdba698 -- idl programs crates` is empty (checked in the repository), so commits `cc49bee` to `fdba698` add only CI, tests, SDK changes and evidence on top |
| IDL (`idl/atp_solana.json`) SHA-256 | `6bfff93ded5747030ca5d6d17a706274237b55aa7c3bc27c8c0d34bbc7614f72` (42 instructions, 15 accounts, 11 events, 36 error codes, spec 0.1.0) |
| Generated codec (`src/generated.ts`) SHA-256 | `bef39a97dac7efba64d6be42d00843fc63581c81390d6fcf7066f1771af838a9` |
| Rust golden vectors (`test/vectors/rust-vectors.json`) SHA-256 | `1afb820803d1ea5d5c8c920d7ee9a92b84b90c931e2bc3701d91bf8c5b696666` |
| IDL address | `Fg6PaFpoGXkYsidMpWxTWqkZLh4wU2Z1QDcY9DH17Wv`: the repository development ID. `provenance.json` records `deployment.status = NOT_DEPLOYED`; no cluster, ProgramData hash or upgrade authority is recorded or implied |
| Protocol version | 2.4.0 as recorded here; the 2.5.0 candidate is in the [API reference](api-reference.md#atp-250-candidate-seller-paid-sin) |
| Release verdict recorded in `provenance.json` | `IMPLEMENTATION_CANDIDATE / NO_PRODUCTION_APPROVAL` |
| Recorded SDK verification | Committed `verify.log` (11 November 2026, Node 22.23.4): 211 tests passed, 1 skipped, 5 todo; it predates the two SDK fixes of 12 November. CI at `a81eb6f` (run `43227800679`, job `sdk`) printed 214 passed, 14 skipped (the runtime flows run only in `sdk-runtime`); see `verify.log` and the [runtime verification](runtime-verification-2026-11-12.md#sdk-test-count). At `fdba698` the count is 214 passed, 20 skipped: the five award flows and the reorg flow are skipped outside their stages |

Dependency pins (exact unless noted):

| Dependency | Version | Role |
| --- | --- | --- |
| `@solana/web3.js` | peer `1.98.x`; verified with `1.98.4` | Connection, legacy transactions, keys |
| `@noble/hashes` | `2.4.0` | SHA-256 and Keccak-256 |
| `@noble/curves` | `2.4.0` | local Ed25519 signature **verification** only (the SDK never signs) |
| `buffer` | `6.0.3` | browser-compatible `Buffer` |
| Node.js | `>=20` (verified with 22) | runtime and tests |
| TypeScript / Vitest / Prettier / esbuild | `6.0.3` / `4.1.9` / `3.9.10` / `0.28.2` | development |

The Anchor TypeScript runtime is **not** used. The program side was built with Anchor 0.30.1 and
Solana SDK 1.18.26 (Rust 1.97.0); these are not SDK dependencies.

The [documentation authority index](../ATP_DOCUMENTATION_INDEX.md) determines authority. The
[protocol specification](../ATP_PROTOCOL_SPECIFICATION.md) owns protocol semantics, and the
[release/security gates](../ATP_RELEASE_SECURITY_GATES.md) own the release verdict. **This
documentation does not change that verdict or close any gate.** Passing SDK tests, native-processor
campaigns and this text do not constitute an audit, a deployment authorization or a production
approval.

## Execution status

| Layer | Status |
| --- | --- |
| SDK vs Rust: byte layouts, PDAs, hashes, instruction encodings, fee arithmetic, packet sizes | Verified against golden vectors produced by the Rust program and crates (no runtime needed) |
| SDK with a mocked `Connection` | Passes in CI (214 passed, 14 skipped at `a81eb6f`; the committed `verify.log` of 11 November shows 211 passed, 1 skipped, 5 todo) |
| Program campaigns of 2026-11-11 (F1/F3, A02/A07, rent-payer, F5, F7) | Executed in the **native processor** against the fixed source, and as **SBF bytecode** in CI (below). Results in the record |
| SDK-built transactions executed on the compiled SBF program, real RPC, local `solana-test-validator` 4.4.1 | **Yes, since 12 November**: CI job `sdk-runtime` (gating), run `43227800679` green at `a81eb6f`, evidence from run `43226432970` at `d48faf7`; 14 flows, 60 transactions. See [runtime verification](runtime-verification-2026-11-12.md) |
| Entire pipeline re-executed outside CI (14 November, commit `3d778b4`) | **All four gating jobs reproduced with identical artifacts and counters** (both SBF ELFs byte-identical, F5/F7 and runtime summaries identical). See [reproduction, 14 November 2026](reproduction-2026-11-14.md) |
| `finalize_award` through the SDK on a local `solana-test-validator` 4.4.1, after a Clock warp of 14.93 days (15 November, commit `fdba698`) | **Yes**: refused before the delay; two awards settled after it (two Ed25519 proofs; transaction signer plus Ed25519), 5 flows, 13 SDK transactions. See the [15 November record](award-runtime-2026-11-15.md) for the method and its limits |
| `REORG`, `STALE_BLOCK` and `OUTCOME_UNKNOWN` through the SDK on a local validator whose ledger is rolled back below a confirmed, not yet finalized transaction (15 November) | **Yes**: all three reported, the Atom returns to its earlier state, a retry lands. A rollback of one validator, not competing forks. See the [15 November record](award-runtime-2026-11-15.md#an-abandoned-fork-reorg-stage) |
| SDK on devnet, mainnet, a multi-validator cluster or any public cluster; exact deadline cut-offs; delegate-performed transitions; off-curve roots; a broadcast dropped in transit; wallet adapters | **Not verified** |

SBF execution of the 2026-11-11 campaigns: **passed** in CI run `43070212658` (ATP-Protocol-Solana commit `3b6f104`, job `sbf`). The program ran as SBF bytecode; SPL Token and the test controller ran as native processors. `audit_two_proof` 6/6 (201 transactions), `audit_account_rollback` 1/1 (154), `audit_rent_payer` 7/7 (53), both stateful fuzz targets with `oracle_mismatches=0`, and the earlier `audit_lifecycle` 1/1 on the new artifact. Highest measured compute was 136,655 units. `audit_auth_context` was not run (it needs an SPL Token ELF).

## Reading order

1. [Getting started](getting-started.md): install from the repository, deployment identity and
   `verify`, pinned reads, the explicit prepare → simulate → write → waitAndReadback flow, the
   signing model, the rent policy and packet-size handling.
2. [API reference](api-reference.md): every public export, the prepare families and the 13 admin
   instructions kept off the facade.
3. [Architecture and design](architecture-and-design.md): program-to-SDK mapping, generated codec,
   golden vectors, finality pinning, trust boundaries and the EVM-versus-Solana comparison.
4. [Security assumptions](security-assumptions.md): what the SDK guarantees and does not, signer
   exposure, the zero-exposure pattern and measured transaction sizes.
5. [Verification and implementation record](verification-and-implementation-record.md): what was
   executed with counts, the entitlement rent-payer finding and what is still lacking.
6. [Runtime verification, 12 November 2026](runtime-verification-2026-11-12.md): the SDK against the
   compiled SBF program on a local validator, the 14 flows, measured sizes and compute, the trimmed
   executable hash, the two SDK fixes and the gaps that remain.
7. [Reproduction, 14 November 2026](reproduction-2026-11-14.md): the full pipeline re-executed
   outside CI with byte-identical artifacts and counters.
8. [CI toolchain pin, `finalize_award` and an abandoned fork, 15 November 2026](award-runtime-2026-11-15.md):
   why CI was red, the Rust pin, how the validator's Clock is moved, the award results, the reorg
   stage, the two runner limits, the corrections to earlier pages and what is still open.
9. [Documentation verification](documentation-verification.json): file hashes, link-check counts and
   the example type-check result.

The [examples](../developer/examples/) `solana-read.ts`, `solana-prepare-simulate.ts` and
`solana-readback.ts` are small, explicitly invoked functions. They do not configure a wallet, choose
a deployment or send a transaction on import. The EVM SDK documentation is in [../sdk](../sdk/README.md).

## Supported consumer scope

- A generated codec for all 42 instructions, 15 accounts, 11 events and 36 error codes, plus
  hand-described model payloads pinned by Rust vectors.
- Explicit deployment verification and finality-pinned reads that fail closed on any mismatch.
- Explicit prepare, simulate, write and waitAndReadback for the 29 public instruction families:
  creation, acceptance and revision, completion, timeout, cancel, dispute opening and filing,
  consensus and independent award (two-proof), fee claims, receipts, publisher metadata (direct and
  chunked buffer), seller inventory, delegation roots, sessions and session vaults, and
  `init_entitlement`.
- SHA-256 package messages, native Ed25519 verify-instruction assembly from **externally produced**
  signatures, and the settle rent-payer policy (`prefund` / `direct`).
- Integer fee quotes that reproduce the program's settlement arithmetic.

## Non-goals

- The Anchor TypeScript runtime, Token-2022 (classic SPL Token only), versioned (v0) transactions
  and Address Lookup Tables (legacy transactions only).
- Automatic retries or fresh salts: an unknown outcome is surfaced as `OUTCOME_UNKNOWN` with the
  signature, and the caller reconciles.
- Admin tooling and role-only instructions (registry, config and token governance, operation roles,
  issuer inventory, emergency recovery): encodable through `buildInstruction`, but not on the facade.
- Key custody and signing of ATP packages. The dev signer in `@sinera/atp-solana-sdk/dev` is for
  tests only.
- Fetching metadata URIs, reconstructing private deadlines, selecting a deployment, or inferring ATP
  state from an application Order.
- Compute-budget (priority-fee) instructions: the prepared-transaction validator admits only ATP,
  native Ed25519 and a declared controller instruction (see
  [getting started](getting-started.md#packet-size-and-compute-budget)).
- Delegated creation by an off-curve Buyer: unsatisfiable by program design.
- Production deployment, mint admission and upgrade-authority disposition, which remain release work.
