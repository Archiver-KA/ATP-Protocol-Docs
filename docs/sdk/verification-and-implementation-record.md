# Verification and implementation record

Documentation date: **6 November 2026**.
Local implementation verification cutoff: **5 November 2026**, with a fresh
format/generated/types/unit/build verification on 6 November before commit.
This is an SDK implementation record, not a protocol release verdict.

## Committed implementation

Repository: Archiver-KA/ATP-Protocol.
Branch: feat/atp-sdk-v0.1.
Parent baseline: bc2891f9290302d208292586b3216904ffda22a0.
Final SDK commit: [09e867cf9351c25e77464974905e5da70f2958c2](https://github.com/Archiver-KA/ATP-Protocol/commit/09e867cf9351c25e77464974905e5da70f2958c2).

| Checkpoint                      | Commit                                                                                                 | Unit/conformance tests in that independently verified state |
| ------------------------------- | ------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------- |
| C0 — ABI/build provenance       | [90e85f2](https://github.com/Archiver-KA/ATP-Protocol/commit/90e85f218fc0e5b98db1494bec4d121d63cd1937) | 25                                                          |
| C1 — hashes/signing/fees        | [35be634](https://github.com/Archiver-KA/ATP-Protocol/commit/35be63431fc534d443f618b7924226372dfac7b6) | 44                                                          |
| C2 — deployment/read            | [b88644b](https://github.com/Archiver-KA/ATP-Protocol/commit/b88644b73fa02767f9acd5479ea34821d7f430e1) | 49                                                          |
| C3 — transaction lifecycle      | [4581098](https://github.com/Archiver-KA/ATP-Protocol/commit/4581098fc177a20e0649f4fb5109436e268003a4) | 55                                                          |
| C4 — session/executor           | [1d641af](https://github.com/Archiver-KA/ATP-Protocol/commit/1d641af720b9fc9bc3eacbd84a313615752c71cc) | 58                                                          |
| C5 — disputes                   | [d93028c](https://github.com/Archiver-KA/ATP-Protocol/commit/d93028cce58494c404f9234fc3c4614804cb2876) | 61                                                          |
| C6 — optional projections/wire  | [72d1fb5](https://github.com/Archiver-KA/ATP-Protocol/commit/72d1fb563b0199468eb1a45b420ff8629a479cd9) | 66                                                          |
| C7 — client/integration/CI/docs | [09e867c](https://github.com/Archiver-KA/ATP-Protocol/commit/09e867cf9351c25e77464974905e5da70f2958c2) | 67                                                          |

Every state passed its available build/tests/import checks before publication.
Patches were applied in order against the pinned base and the final tree was
compared byte-for-byte with the reviewed bundle. The published tree's 133 changed
files were also checked against their expected Git blob hashes.

Existing Solidity, protocol tests, vendored dependencies and Python files remain
byte-identical to the baseline. Only existing README/.gitignore files changed for
navigation/tracking; the SDK and workflow are additions.

## Verification results

| Check                                                            | Actual result                    | Scope/evidence                                                                                                                               |
| ---------------------------------------------------------------- | -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| Clean install                                                    | PASS                             | npm ci                                                                                                                                       |
| Format/generated ABI/model/provenance/source and API types/build | PASS                             | Fresh verification before the 6 November commit                                                                                              |
| SDK unit/conformance                                             | 67/67, no skips                  | Normative schema/enums, hashes, metadata/wire, provenance, errors and client behavior                                                        |
| Real-stack Anvil                                                 | 13/13, no skips                  | Direct/revision/inventory/timeout, session/executor, all consensus routes, award, contract root, config rotation, projections and RPC errors |
| Foundry default                                                  | 367/367, no skips                | Existing protocol suites                                                                                                                     |
| Foundry ci                                                       | 367/367, no skips                | Same suites with stronger fuzz/invariant settings                                                                                            |
| Python metadata                                                  | 21/21                            | Existing builder verification                                                                                                                |
| Tarball consumer                                                 | PASS                             | Clean consumer install and ESM import                                                                                                        |
| Browser bundle                                                   | PASS                             | Compatibility build; not a browser-wallet journey                                                                                            |
| Acceptance replay                                                | C0–C7 PASS                       | Ablated feature fails acceptance; current implementation passes                                                                              |
| Protocol format                                                  | Exit 0                           | Existing protocol formatting                                                                                                                 |
| Protocol high-severity lint                                      | Exit 0 with one existing warning | Receipt test mask expression at test/receipt/ATPReceipt.t.sol:225                                                                            |

The two Foundry profiles execute the same 367 tests; the record does not claim
734 distinct tests. Local tools were Node 24.22.1, npm 11.9.0, Foundry 1.7.1,
Solc 0.8.24, TypeScript 6.0.3 and viem 2.53.1.

Evidence is retained under the pinned implementation's
[evidence directory](https://github.com/Archiver-KA/ATP-Protocol/tree/09e867cf9351c25e77464974905e5da70f2958c2/sdk/typescript/evidence).
The [GitHub Actions run](https://github.com/Archiver-KA/ATP-Protocol/actions/runs/42142708169)
is a separate post-push check. Its live status controls that run; recorded local
results must not be presented as a completed remote CI result.

## RED/GREEN and resolved review findings

Checkpoint previews preceded implementation. Original RED logs record runnable
acceptance failures; original GREEN logs record the corresponding passing
behavior. Setup/import/tool errors were not counted as functional RED.

| Fix loop | Finding                                                                                                                      | Resolution and test evidence                                                                                                |
| -------- | ---------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| F01      | Generic view lacked runtime verification; simulation used an unpinned latest call; receipt timeout lost unknown/hash context | Three reproducers failed first; verify reads, simulate at the same canonical hash, retain typed unknown/hash context; GREEN |
| F02      | CaseTraceKind was missing; wire JSON could silently lose/alter unsupported values                                            | Independent normative enum and unsafe serialization tests failed first; complete enum and strict codec; GREEN               |
| F03      | Artifact provenance hashed ASCII hex rather than bytecode bytes                                                              | Sixteen independent crypto checks failed first; hash decoded bytes; GREEN                                                   |
| F04      | Compiler labels were not checked against actual artifact metadata; pins omitted dependency/config coverage                   | Actual/mutated artifact tests failed first; validate compiler/settings/bytecode and pin 291 files; GREEN                    |

Initial C3/C5 type checks also identified overly narrow dynamic ABI inference
and an insufficiently narrowed typed-data union. The types were corrected;
strict checking was not disabled. A formatter-moved type-test directive was
placed at the intended bigint property without weakening that assertion.

Anvil fixtures use explicit latest reads and compare Ethereum addresses by value.
These corrections did not cause the SDK to silently downgrade finalized reads or
skip identity checks.

## Evidence interpretation

Feature-ablation replay is a reproducible test-sensitivity check of the current
tree, not a reconstructed historical snapshot. Chronological RED/GREEN logs are
separate. Exact preimage snapshots were not archived for every initial checkpoint;
F01 has before/after digests, and replay records its test/source digests.

The agent performed implementation and self-review. This record does not invent
an independent reviewer or external certification.

The original review bundle had manifest SHA-256
204505764cd1981d33397959546bae15cc8ee5ed40d90c6f99f9fd1f396308cb.
Its pre-approval records described their then-current state. The user's explicit
6 November instruction subsequently authorized the code commits and separate
English SDK documentation commit. It did not authorize merge, npm publication,
deployment or production promotion.

## Remaining scope boundaries

- No npm publication or contract deployment was performed.
- No new live BSC RPC verification, unpause or economic broadcast was performed.
- No sinera-app migration or output-parity rollout was performed.
- Browser bundling does not establish a provider/wallet end-to-end result.
- AA/EIP-7702, gas sponsorship and operational services are not implemented here.
- Unavailable private deadlines remain unavailable without verified history.
- Protocol release/security/formal/operational gates remain owned by
  ATP_RELEASE_SECURITY_GATES.md and are not closed by this record.
