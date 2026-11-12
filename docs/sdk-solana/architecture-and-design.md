# Architecture and design

## Authority and scope

The SDK is a TypeScript consumer layer for the ATP 2.4 Solana program candidate
(`programs/atp-solana`). It is independent of React, application authentication, databases and wallet
vendors, and it does not use the Anchor TypeScript runtime. The
[protocol specification](../ATP_PROTOCOL_SPECIFICATION.md) remains normative. A mismatch between
program, IDL and SDK blocks acceptance; the SDK is never allowed to become a new specification.

Status: implementation candidate, program not deployed, no external audit; the SDK has executed
against the compiled SBF program on a local validator in CI but on no public cluster
([README](README.md), [runtime verification](runtime-verification-2026-11-12.md)).

## Layers

| Layer | Responsibility | Boundary |
| --- | --- | --- |
| Generated codec (`generated.ts`) | Discriminators, account roles in wire order, Borsh type descriptors and TypeScript types for 42 instructions, 15 accounts, 11 events, 36 errors | Produced from `idl/atp_solana.json` by `scripts/generate.mjs`; `--check` fails on drift |
| Model (`model.ts`, `borsh.ts`) | Payloads the IDL carries as opaque `bytes` (CreateParams, Atom, Decision, Terms, ...) and a strict Borsh 0.10 engine | Hand-described; pinned only by the Rust vectors |
| Hashing / messages (`hashing.ts`, `constants.ts`) | Every hash and signing message the program computes | Offline; never authorizes or submits |
| Ed25519 (`ed25519.ts`) | Native verify-instruction assembly from external signatures and a port of the program's binding check | Never signs; the native program does the cryptography |
| Read / verification (`read.ts`, `accounts.ts`) | Deployment identity, pinned snapshot, typed reads | No signer required; failure is never read as absence |
| Preparation (`creation.ts`, `lifecycle.ts`, `disputes.ts`, `delegation.ts`, `metadata.ts`, `rent.ts`) | Preflight mirroring handler and model rules, unsigned transactions for the 29 public instructions | No admin or role-only preparation; no signing |
| Transactions (`transactions.ts`) | Assembly validation, size limit, simulate, write, waitAndReadback | Only an SDK-created simulation can be written; explicit signers |
| Errors / events (`errors.ts`, `events.ts`, `fees.ts`) | Typed errors, trusted event decoding, fee quotes | Decoded from synthetic logs only so far |
| Facade (`client.ts`) | `createAtpSolanaClient`: binds connection and a frozen deployment | The intended entry point |

## Program to SDK mapping

| Program side | SDK side |
| --- | --- |
| `idl/atp_solana.json` (42 instructions) | `generated.ts`; `buildInstruction` encodes all 42; `publicInstructions` (29) are the facade, `adminInstructions` (13) are not |
| `lib.rs` `package` and `resolution_package` | `packageMessage`, `resolutionPackage`, `creationMessage`, `consensusBody`, `awardBody` |
| `creation.rs` `prepare` (compact `CreateInput` expansion) | `expandCreateParams`, `checkCreateParams`, `prepareCreation` |
| `crates/atp-protocol` `settlement`, lifecycle, asset | `quoteSettlement`, `canonicalDecision`, `atomTiming`, `prepareSettlement`, model enums |
| `crates/atp-auth` `verify_instruction` | `encodeEd25519InstructionData`, `verifyEd25519Binding` (parity checked on 10 cases) |
| `crates/atp-auxiliary` delegation (`Terms::validate`, `Session::consume`) | `validateTerms`, `consumeSession`, `actionFor` |
| `projections.rs` (atom key, receipt, metadata) | `atomKey`, `receiptSnapshotHash`, `metadataDigest`, `validateMetadataInput`, `prepareMetadataPublish`, `prepareMetadataBuffered` |
| `Settle` accounts (`actor`, `rent_payer`, `entitlement`, ...) | `settleAccounts`, `settleTransaction`, rent policy in `rent.ts` |
| `init_entitlement` | `prepare.initEntitlement`, prefund policy |
| Anchor `emit!` events | `decodeEventsFromLogs` |
| Anchor framework and ATP error enums | `decodeCustomError`, `decodeTransactionError`, `decodeLogError`, `asAtpError` |

## Generated codec from the IDL

`scripts/generate.mjs` reads the IDL and writes `src/generated.ts`. `provenance.json` records the IDL
SHA-256, the program source commit, the SHA-256 of 14 pinned files (the IDL, six program sources, five crate
sources, the Rust vector test and the vector fixture) and the generated file's hash. `npm run check:generated` and the
`F03`/`F04` tests fail on any drift. At the documented commit the IDL hash is
`6bfff93ded5747030ca5d6d17a706274237b55aa7c3bc27c8c0d34bbc7614f72`.

Limits of the generator, recorded rather than guessed:

- Model payload types are **not in the IDL**. They are described by hand in `model.ts` and pinned only
  by the Rust vectors, so a model change is caught by the vector test, not by `generate --check`.
- Anchor framework error names are hand-ported from anchor-lang 0.30.1 and are not in the IDL.

## Conformance mechanism: Rust to TypeScript golden vectors

The program's Rust test `programs/atp-solana/tests/sdk_vectors.rs` produces
`sdk/typescript/test/vectors/rust-vectors.json` from the real program and crates. The Rust test **fails
if the committed JSON is stale** (`ATP_UPDATE_SDK_VECTORS=1` rewrites it for review). The TypeScript
tests then require byte equality. The fixture has 14 sections: `meta`, `keys`, `pdas` (20),
`borsh` (22), `accounts` (16), `events` (11), `hashes` (27), `ed25519` (10 cases), `instructions` (47),
`transactionSizes` (5), `fees` (1,287 cases), `delegation`, `runtime` (8) and `errors` (15).

This is the whole conformance claim: the SDK reproduces what the Rust code produces. It is evidence of
byte-level agreement, not evidence of behaviour on a runtime. Where Anchor's behaviour was read from
source rather than executed (for example `init_if_needed` debiting an empty `rent_payer` 0 lamports
after an exact prefund), it is listed in the
[gaps table](verification-and-implementation-record.md#still-lacking-fixture-or-runtime).

## Finality and slot pinning

Solana has no `eth_call` at a block hash. The SDK approximates the pinning this way:

1. One `getMultipleAccountsInfoAndContext` call fetches the identity accounts (program, ProgramData,
   Registry, Config, Award authority), the Clock sysvar and every target, at `finalized` (default) or
   `confirmed`. Accounts therefore come from one bank. At most 100 accounts per snapshot.
2. The Clock sysvar slot must equal the response context slot, or the read fails (`RPC_ERROR`).
3. The block of that slot is fetched, and fetched **again** after decoding. A different hash or a
   missing block is `REORG`.
4. `deploymentSlot` and `minContextSlot` produce `STALE_BLOCK`.
5. Time-dependent facts use that snapshot's Clock `unixTimestamp`, never the local clock. Execution
   happens later, so preflight is advice; the program is authoritative.

There are no historical reads. `finalized` is the default for `read.*`; `prepare.*` and `simulate`
default to `confirmed` (an explicit decision recorded in the API reference). Legacy transactions only.

## Trust boundaries

| Party | Trusted for | Not trusted for |
| --- | --- | --- |
| The `Deployment` object | everything it names: genesis hash, program, ELF hash, upgrade authority, domain, config | It must come from a reviewed deployment record; it is not derived from the RPC |
| The RPC provider | availability | The SDK verifies the identity accounts on every read and re-checks the block hash. A lying RPC can still withhold data or serve a stale `confirmed` view |
| The program | authoritative enforcement | The SDK mirrors rules for preflight only |
| The wallet or custody system | producing Ed25519 package signatures and transaction signatures | `write` checks the message is unaltered and the signature is valid for the expected key |
| A controller (outer) program | forwarding CPI faithfully | Any account listed as signer in its instruction lends it that privilege. See [security assumptions](security-assumptions.md) |
| Native Ed25519 precompile | cryptographic verification before ATP runs | ATP only binds key, message and offsets; it relies on the runtime having verified the instruction |

## EVM SDK versus Solana SDK

| Concern | EVM SDK | Solana SDK |
| --- | --- | --- |
| Client | `createAtpClient({ publicClient, deployment })` | `createAtpSolanaClient({ connection, deployment })` |
| Identity | chain ID, module addresses and runtime Keccak hashes | genesis hash, program, ProgramData SHA-256 and upgrade authority, Registry domain, Config |
| Read pinning | `eth_call` at a block hash (EIP-1898) | one multi-account read, slot block-hash re-check; no historical slot reads |
| Read commitment | `finalized` / `safe` / `latest` / block number | `finalized` (default) or `confirmed`; `processed` refused |
| Signing | EIP-712 typed data; ERC-1271 for contract wallets | 32-byte SHA-256 package; native Ed25519 instruction **or** transaction signer; controller CPI for PDAs |
| Approvals | separate ERC-20 `approve` to the Vault | none: the payer signs the SPL transfer inside `create_atom` |
| Atom id | Keccak of (chain, core, buyer, salt) | PDA `("atom", buyer, salt)`; plus `atomKey` = SHA-256 with domain, program and Atom address |
| Deadlines availability | unavailable from Core (private deadlines are not readable) | full Atom model decoded, timing computed from the Clock sysvar |
| Prepared output | calldata and typed data | unsigned instructions, account metas with role paths, required signers, bound messages, size |
| Size limit | gas | 1,232-byte packet, hard check (`PACKET_TOO_LARGE`) |
| Executor | `bindExecutor` (factory clone) | session vault PDA (`executorFunded`) |
| Rent | not applicable | settle `rent_payer` policy (`direct` / `prefund`) |
| Errors | ABI custom errors | IDL codes 6000 to 9008 plus Anchor framework codes; extra `ACCOUNT_MISMATCH`, `NOT_FOUND`, `PACKET_TOO_LARGE`, `RENT_PAYER_EXPOSED` |
| Metadata digest | Keccak of canonical JSON | Keccak-256 of the exact bytes (`metadataDigest`); no JSON canonicalizer |
| Hash family | Keccak / EIP-712 | SHA-256 / Borsh. Deliberately **not** byte-compatible with EVM |
| Verification status | CI green on `main` after the 12 November merge, npm package not published (see the [EVM pages](../sdk/README.md)) | vector evidence for the SDK; program campaigns run natively and against SBF bytecode in CI; SDK executed against the SBF program on a local validator in CI (14 flows), not on any public cluster |

## Design decisions worth knowing

- **Prepare is not sign.** `prepare.*` returns data to review. Signatures arrive from outside, and the
  SDK refuses a signature that does not verify for the package.
- **Assembly is the choke point.** Every prepared transaction passes `assemble`, which decodes each ATP
  instruction against the IDL account roles (address, writability, signer flags), requires Ed25519
  verifiers to be bound to a declared message and to precede the ATP instruction, enforces the packet
  limit and, with a controller, checks the forbidden signers. `simulate` and `waitAndReadback` re-run
  it. The consequence: instructions of other programs, including compute-budget instructions, are
  rejected.
- **No automatic recovery.** Salts are caller-chosen and permanent (an Atom PDA is `buyer` + `salt`).
  The SDK reports `OUTCOME_UNKNOWN` with a signature rather than retrying.
- **The facade is small on purpose.** 13 governance and recovery instructions are kept off it so an
  integration cannot reach them by accident.
