# Architecture and design

## Authority and scope

The SDK is a TypeScript consumer layer for the ATP 2.4 executable candidate.
It is independent of React, application authentication, database state and wallet
vendors. The protocol specification remains normative; the stage machine and
conformance matrix map requirements to implementation/evidence. Any source,
specification or ABI mismatch blocks acceptance rather than silently making the
implementation a new specification.

The contract baseline is bc2891f; the SDK implementation is 09e867c.
This work adds SDK code and CI, and changes existing README/.gitignore navigation.
Existing Solidity, protocol tests, vendored dependencies and Python files remain
byte-identical to the contract baseline.

## Layers

| Layer                | Responsibility                                                            | Boundary                                                                        |
| -------------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Generated ABI/model  | Concrete public interfaces and canonical field layouts                    | Generated from pinned contracts, not an incomplete internal IAtomCore interface |
| Hashing/signing      | Policy, intent, decision, config/session identifiers and EIP-712 payloads | Offline functions do not authorize or submit                                    |
| Read/verification    | Deployment bindings, canonical observations and typed views               | No signer required; failure does not become absence                             |
| Preparation          | Typed public action allowlist and explicit transaction previews           | No role-admin or internal consume/settle shortcut                               |
| Simulation/write     | Actual caller/context checks, deliberate wallet submission                | Simulation cannot guarantee a future mined outcome                              |
| Reconciliation       | Receipt, payload, emitter and Core readback checks                        | Inclusion and ATP finality remain separate                                      |
| Optional projections | Fee claims, receipt and metadata                                          | Projection/collection failure does not undo settlement                          |

The bound client clones and freezes its deployment configuration. Prepared
calldata is immutable and checked again. A write handle must originate from the
SDK's simulation path; the consumer still explicitly supplies the wallet.

## Protocol mapping that controls API design

| Protocol fact                                                                 | SDK implication                                                           | Requirement/evidence reference       |
| ----------------------------------------------------------------------------- | ------------------------------------------------------------------------- | ------------------------------------ |
| Atom ID binds chain, Core, Root Buyer and salt                                | Never use an application Order ID or a global sequence                    | ATP-C03; INV-31                      |
| Intent domain is exact Core; admission/dispute domain is exact ACM            | Separate payload builders and independent digest checks                   | ATP-C04/C05; spec sections 5 and 20  |
| Payer is the immediate creation actor; refund beneficiary is Root Buyer       | Preserve root/payer/signer/operator distinctions                          | ATP-C06; INV-32                      |
| Vault performs transferFrom                                                   | Approve the config-bound Vault                                            | Spec section 6; wallet/funding guide |
| Creation uses active config; existing Atoms keep snapshots                    | Historical reads/settlement cannot substitute active config               | INV-27/33                            |
| Creation pause is prospective                                                 | Do not reject valid existing-Atom exits merely because creation is paused | ATP-C13                              |
| Deadlines use strict-before actions and at-or-after timeouts                  | Test t-1, t and t+1; UI time grants no authority                          | INV-23/24                            |
| Only five delegated action bits exist                                         | No delegated dispute authority; exact scopes/caps remain enforced         | Spec section 11; INV-32              |
| SessionExecutor only proxies creation                                         | Operator is not payer/delegate; do not offer arbitrary execute            | Wallet/funding guide                 |
| A disputed timeout may only advance procedure                                 | Report success separately from finalized                                  | ATP-C30; INV-12                      |
| Exact consensus coalition/submitter and independent award quorum are required | Separate consensus and award builders; canonical two-signature proof      | INV-07–11/30/36/37                   |
| First successful finalization wins                                            | No reserved priority, pending award or terminal arbitration fallback      | INV-01/02/25                         |
| Fees are snapshot obligations with route-specific rounding                    | Quote bigint amounts; distinguish claims from paid cash                   | INV-16/34/35                         |
| Receipt and metadata are optional                                             | Never insert them into the settlement critical path                       | INV-22; spec sections 13 and 19      |

## Read-model limitations

Core does not expose a complete getAtom getter. atomStatus and receiptData do
not expose every deadline, policy or pending revision. A verified history adapter
would need creation/revision calldata, trusted logs, block timestamps and hash
commitments. Executor wrappers require their own decoder; arbitrary wallet
wrappers may require retained intent evidence or trace support.

The current SDK returns unavailable for missing private deadline information.
It does not read private storage slots or guess from wall-clock/application state.
The same rule separates metadata publisher assertions, verified Core facts and
commercial application/CAEM records.

## Provenance and reproducibility

Generation pins 291 source/dependency/config files, normative type strings and
enum references, and documentation checksums. It validates actual artifact
compiler version, optimizer, viaIR, EVM target, metadata hashing and resolved
bytecode before recording provenance. Bytecode SHA-256 hashes decoded bytes;
ABI hashes refer to the generated ABI representation.

Full deployed runtime identity remains a separate input: template runtimes
cannot establish immutable values in an actual deployment. A matching protocol
version string alone is insufficient to establish deployment identity.

## Checkpoint sequence

| Checkpoint | Deliverable                                                              | Main dependency        |
| ---------- | ------------------------------------------------------------------------ | ---------------------- |
| C0         | ABI/model, pinned build and artifact provenance                          | Protocol/spec baseline |
| C1         | Hashes, signing codecs, identifiers and fee quote                        | C0                     |
| C2         | Deployment verification, typed errors and canonical reads                | C1                     |
| C3         | Public lifecycle/inventory calls and explicit transaction/readback path  | C2                     |
| C4         | Bounded sessions and verified executor flows                             | C3                     |
| C5         | Actual-case-bound consensus and award flows                              | C4                     |
| C6         | Fee/receipt/metadata helpers and strict wire serialization               | C5                     |
| C7         | Bound client, integration/package checks, examples, CI and documentation | C6                     |

The eight proposed states were verified independently before being committed.
They were sliced from code that had already undergone the recorded TDD/fix
loops; RED commits were not pushed to GitHub.

## Integration work outside this change

The isolated consumer proves package import and API compatibility. It does not
prove sinera-app output parity or authorize an application rollout. A future App
integration should replace one read adapter at a time, preserve historical
locators and verify consumer contracts before enabling a write path.

AA, EIP-7702, gas sponsorship, on-ramp operations, mobile wrappers and operational
indexer services have their own integration/test scope. The current source
release verdict and all existing protocol security/formal gates remain unchanged.
