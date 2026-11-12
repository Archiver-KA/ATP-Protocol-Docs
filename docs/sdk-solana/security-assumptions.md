# Security assumptions

> **Candidate status.** The Solana program is not deployed, has had no external audit and has no
> production approval. This page states what the SDK is built to guarantee, what it cannot, and the
> exposure analysis behind the rent-payer policy. It is non-normative and does not change the release
> verdict. Program evidence cited comes from native-processor runs, from SBF execution in CI run `43070212658`
> ([record](verification-and-implementation-record.md)) and, since 12 November, from the SDK running
> against the SBF program on a local validator ([runtime verification](runtime-verification-2026-11-12.md)).

## What the SDK guarantees (by construction, verified by tests)

| Guarantee | Mechanism | Evidence |
| --- | --- | --- |
| Reads come from the deployment you named | Genesis hash, program to ProgramData link, ELF SHA-256, upgrade authority, Registry domain, Config and Award authority PDAs are checked on **every** read | mocked-`Connection` tests (C2); never against a real ProgramData |
| One consistent view | One multi-account fetch plus a block-hash re-check (`REORG`) | C2 |
| Failure is not absence | RPC errors are `RPC_ERROR`; a missing required account is `NOT_FOUND` | C2 |
| Wire formats equal the program's | Layouts, PDAs, hashes, messages, instruction data and metas, fee arithmetic, packet sizes compared with Rust-produced vectors | C0, C1, C3 to C6 |
| The SDK never signs an ATP package | Signatures are externally produced and verified locally (strict RFC 8032) before assembly | C1, C3, C5 |
| No hidden signer or transaction | `prepare.*` returns unsigned data. `write` accepts only an SDK simulation, exactly the required signers, an unaltered message and valid signatures | C3 |
| No hidden retry | `maxRetries: 0`; unknown outcome is `OUTCOME_UNKNOWN` with the signature; no new salt | C3 |
| Events cannot be forged by a sibling program | Only `Program data:` lines emitted while ATP is the innermost invoked program are decoded; truncation is reported | C6 (synthetic logs) |
| No lamports are stranded by the SDK | It emits no System transfer into an Entitlement PDA; rent is paid only inside ATP's `init_entitlement` or `init_if_needed` | C3; program behaviour in the native rent-payer campaign |

## What the SDK does not guarantee

- **That a transaction will succeed or has the effect shown.** Preflight mirrors handler and model
  checks at the observed slot. State and chain time can change before execution. The program is
  authoritative.
- **That the RPC is honest.** Identity accounts are verified on every read, but a hostile provider can
  still withhold data or serve a stale `confirmed` view. Use `finalized` where it matters.
- **That the `Deployment` object is right.** It is trusted input and must come from a reviewed
  deployment record. The ELF hash convention is the SDK's own (SHA-256 of the executable with trailing zero bytes
  trimmed, not the raw file hash); it matched a real ProgramData on a local validator on 12 November
  ([details](runtime-verification-2026-11-12.md#deployment-identity-the-executable-hash)).
- **Anything about a deployment.** None exists. The IDL address is a development ID.
- **That behaviour on a public cluster equals behaviour on a local validator or in the native
  processor.** The SDK has run against the compiled program only on a single local
  `solana-test-validator`; devnet, mainnet, forks, dropped broadcasts and congestion were not exercised.
- **Key custody.** The dev signer is for tests only; production signatures must come from the root's own
  wallet or custody system.
- **Controller safety.** No controller program ships with the SDK. Wrapping an ATP instruction in a
  controller is the integrator's responsibility ([Controller trust](#controller-trust)).
- **Token semantics beyond classic SPL Token.**

## Signer exposure analysis

Terms: an **Ed25519-proof signer** authorizes by a detached signature over a package that is verified
by the native Ed25519 program; it is not a transaction signer. A **transaction signer** is a key in a
transaction signature slot.

| Asset or key | Exposed to an untrusted outer (controller) program? | Why |
| --- | --- | --- |
| Escrowed tokens | **No** | They move only by ATP's own PDA-signed CPIs to the parties fixed in the Atom snapshot |
| Ed25519-proof signers (Buyer, Seller, committee members) | **No** | They appear only as non-signer accounts; there is no signer privilege to lend |
| A key listed as **signer** in an instruction of an untrusted outer program | **Yes** | A CPI caller receives every signer privilege of the accounts it is given for that instruction and can, for example, System-transfer that signer's lamports |

In the settle path, that third row concerns `rent_payer`. It has no protocol authority (it is never an
actor, vote, beneficiary or delegation party), so the exposure is purely lamports. The native
campaign `adversarial_controller_can_drain_a_funded_rent_payer_but_not_an_empty_one` shows a test-only
controller draining all of a funded `rent_payer`'s 10,000,000,000 lamports although ATP needed none of
them, and taking 0 from an empty one.

Rules:

- Never list a funded wallet as `rent_payer` in a non-ATP outer instruction. The SDK throws
  `RENT_PAYER_EXPOSED` for `direct` under an outer program unless `acknowledgeSignerExposure: true`,
  and for a prefund funder that appears in the controller instruction.
- If you must use `direct` under a controller, use a dedicated low-balance relayer key. If
  `rent_payer` is itself a party key, its transaction signature is a genuine signature of that key for
  the whole transaction (ordinary Solana semantics, not an ATP vote path), which is a further reason to
  use a dedicated key.

## The zero-exposure pattern

Send one transaction (or two, see sizes below):

1. A top-level ATP `init_entitlement` with `payer` = the funding wallet, which is also the fee payer.
2. The controller instruction (route 2 or 3) with `rent_payer` = a freshly generated keypair that
   holds 0 lamports.

The Entitlement exists before `Settle` runs, so the empty key is never debited, and the funding wallet
appears in no controller account list. In the SDK this is `rent: { mode: 'prefund', funder }`; the
empty key is returned as `ephemeralRentPayer` and passed to `write`.

`init_entitlement` is permissionless and **closes the stranded-lamports race**. It creates and binds a
fresh Entitlement, or verifies an existing one without debiting the payer. It changes no Atom state,
moves no tokens, needs no authority and works in any Atom state, including terminal ones. Native
campaign results (see the [record](verification-and-implementation-record.md)):

- If another settlement creates the shared Entitlement after the client read "absent", the funder loses
  only the fee and the Entitlement still holds exactly rent.
- A raw System-transfer prefund in the same race **does** strand 1,733,040 lamports in the existing
  program-owned Entitlement with no way to return them. This is why the SDK never emits one.
- If the settlement fails in the same transaction, `init_entitlement` rolls back with it; only the fee
  is charged.

## Measured transaction sizes

Legacy transaction limit: 1,232 bytes. Sizes are serialized bytes of the signed transaction.

| Transaction | Bytes | Source of the number |
| --- | ---: | --- |
| `create_atom`, no Ed25519 proof | 875 | Rust bincode vector `create/noProof`, equal to the SDK estimate |
| `create_atom` with one Ed25519 Buyer proof | 1,055 | Rust vector `create/ed25519Buyer` |
| Route 1 (Buyer+Seller) consensus, two Ed25519 proofs | **1,083** | Rust vector `consensus/twoEd25519`, equal to the SDK estimate |
| Route 1 + `init_entitlement` + empty ephemeral rent payer (two signatures) | **1,194** | Rust vector `consensus/initEntitlementEphemeralRentPayer`, equal to the SDK estimate |
| Settle with a distinct `rent_payer`, direct | 542 | Rust vector `cancel/distinctRentPayer` |
| Route 1 wrapped in a controller with a distinct funder | 1,322 | SDK computation; rejected `PACKET_TOO_LARGE`. Route 1 needs no controller |
| Mixed route via controller (`init_entitlement`, one Ed25519 proof, ephemeral payer), **SDK-built** | **1,110** | SDK test; **excludes the controller's own accounts and data** (122 bytes of headroom before those) |
| Same mixed route, **measured in the Rust harness with the test controller** (three signers: wallet, operator, ephemeral) | **1,209** | `audit/run-2026-11-11/rent-payer-zero-exposure/native.log`; 1,261 with the harness's compute-budget pair |
| Direct `init_entitlement` + `confirm_completion` | 653 | same log; 705 with the compute-budget pair |

The two mixed-route figures are different measurements, not a discrepancy: 1,110 is what the SDK
builds without the controller's own accounts and instruction data; 1,209 is the full transaction with
the test controller and three signers.

**Consequence.** The measured mixed-route transaction (1,209 B) leaves 23 bytes. One compute-budget
instruction costs about 40 bytes (the ComputeBudget program key alone is 32), so **no compute-budget
instruction fits**. The single-transaction form therefore runs at the default compute limit with no
priority fee. If more compute is needed (the highest SDK transaction measured under SBF on a local validator was 132,411 CU, so none was needed there), send `init_entitlement`
in a prior transaction; it is idempotent and the initialised Entitlement is used by whichever
settlement of that triple runs. Note that the SDK cannot currently add compute-budget instructions to
a prepared transaction at all (see [getting started](getting-started.md#packet-size-and-compute-budget)).

Largest transactions seen across the native campaigns (the SDK on a local validator peaked at 1,209 bytes): 1,211 (rent-payer), 1,154 (F1/F3), 1,151 (F5),
1,134 (A02/A07), 1,080 (F7). None exceeded 1,232.

## Program and deployment assumptions

### Upgrade authority

The upgradeable-loader upgrade authority can replace the program. It is a separate custody trust
boundary and must be explicitly disposed of for any release. `Initialize.admin` must be the upgrade
authority in the program's ProgramData, and initialisation should precede removing or changing that
authority. The SDK pins `programData.upgradeAuthority` (a key, or `null` for immutable) and optionally
`programData.slot`, which turns an upgrade into `DEPLOYMENT_MISMATCH`. Which authority a real
deployment would use is undecided: no deployment exists.

### Deployment-domain uniqueness

`Registry.domain` is bound into every package. It must uniquely identify the cluster and deployment,
for example a pinned genesis hash combined with a deployment nonce. Solana exposes no chain-ID sysvar,
and initialisation cannot prove uniqueness across cloned clusters. Reusing a domain together with the
program ID can permit cross-cluster package replay. The SDK checks `genesisHash` and the Registry
domain against your `Deployment`, but it cannot make a domain unique. Never use the test domain
`[9; 32]` in a deployment.

### Classic SPL Token only

Mints must be classic SPL Token, admitted by the program with positive supply and mint and freeze
authorities already revoked. Token-2022 mints and extensions (hooks, transfer fees, mutable
extensions) are unsupported and would need their own admission and exact-transfer analysis.
Token-2022 as a substitute token program was not exercised even as a negative case (it is not loaded
in the native genesis).

### Controller trust

EVM contract wallets and ERC-1271 callbacks have no automatic Ed25519 equivalent. Off-curve roots and
the procedural authority endpoints authorize only through a controlling program's CPI. ATP checks
presence and constrains signing paths but does not prove the controller's PDA derivation,
independence, upgrade policy or future willingness to sign. A real controller needs its own review.
Mixed routes 2 and 3 and `attest_filing` require such a controller. They have run end to end through
the audit test controller built as SBF on a local validator (12 November), but **no production or
reviewed controller exists**, and off-curve commercial roots remain unverified because the test
controller signs only its endpoint PDAs.

### Ed25519 precompile reliance

The program does not verify Ed25519 signatures itself. It binds the key, message and offsets of a prior
native Ed25519 instruction in the same transaction (`atp_auth::verify_instruction`) and **relies on the
runtime having verified that instruction before ATP runs**. The native campaign makes this explicit:
with the admission step skipped, ATP accepts a transaction carrying a corrupt Buyer proof and
finalizes, "by design". On a real cluster the runtime is expected to verify the precompile before the
program runs, but in the ProgramTest campaigns that path was not executed: the harness composes the Solana SDK's real verifier with
bank execution as a stand-in for a validator. On 12 November the validator's own precompile verified
SDK-assembled instructions on a local validator (a corrupted signature was rejected with
`InstructionError[0, Custom(2)]`). The SDK helps by verifying signatures locally before
assembly and by predicting the binding result, but it does not replace the runtime check.

### Not an audit

Source review, native-processor campaigns, the SDK's tests and this text are not an external audit,
formal proof or production promotion. Deployment-domain uniqueness, real wallet and controller
programs, admitted mints, upgrade-authority disposition and independent conformance and security
review remain release work.
