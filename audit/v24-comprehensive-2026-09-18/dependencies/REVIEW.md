# Compiler and dependency applicability review

Date: 18 September 2026. Scope: current 67-source production compiler closure, solc
0.8.24, optimizer 500, via IR, Cancun. This review establishes specific applicability
evidence; it is not a proof that the compiler or dependencies contain no defects.

Primary inputs were downloaded from the official
[Solidity bug catalog](https://docs.soliditylang.org/en/latest/bugs.html) and
[OpenZeppelin repository advisory API](https://api.github.com/repos/OpenZeppelin/openzeppelin-contracts/security-advisories?per_page=100).
URLs, acquisition timestamps and hashes are in [retrieval.json](retrieval.json).
The raw public responses are retained locally.

## Compiler

Four catalog entries include compiler version 0.8.24:

| Entry | Applicability to this candidate |
|---|---|
| SOL-2026-5, memory bytes element deletion | The reported defect is in the legacy evmasm pipeline. This candidate uses via IR, so its documented pipeline condition is absent. |
| SOL-2026-4, spill slot collision across mutual recursion | No internal recursion cycle was found in the resolved source call graph, including modifier invocation and possible overrides. No inline Yul function cycle or recursive struct type was found. The reported source-level prerequisite is absent in the inspected closure. |
| SOL-2026-2, unsound spill in mutual recursion | The required mutually recursive/intersecting internal call cycles were not found in the same source graph. |
| SOL-2025-1, lost storage-array writes across the slot boundary | No custom source storage layout or arbitrary user-chosen storage slot is exposed by ATP. The eight recorded `.slot` assignments are stock StorageSlot helpers; the relevant ShortStrings path forwards its existing storage reference. Ordinary dynamic/mapping allocations still rely on the usual inability to target a Keccak storage boundary. This is a stated cryptographic/storage premise, not an unconditional exclusion of every theoretical layout. |

The generated [applicability evidence](applicability-evidence.json) records 433 function
or modifier bodies, 491 resolved internal edges, zero unresolved internal calls and
zero recursion cycles. The 109 external-call edges are deliberately excluded from
internal recursion: external calls have separate EVM memory frames. Those callbacks
still require ordinary protocol-level reentrancy review.

The AST input matches the previously bound compiler input and all 67 source contents
match current files exactly or after CRLF/LF normalization. This lane does not replay
the compiler or prove the generated Yul/bytecode. Retained AST output and a source
graph cannot substitute for independent artifact reproduction. There is no automatic
compiler upgrade in this review: changing compiler/pragma requires a new build,
runtime-size check and affected proof/test evidence.

## OpenZeppelin

All **33 actually compiled OpenZeppelin files** match the official `v5.0.2` release
archive after line-ending normalization. Both raw local and upstream hashes and the
archive URL/hash are retained. A fresh HTTPS acquisition on the recorded date matched
the cached archive, and the runner enforces its pinned hash. Catalogs, acquisition
records and runner bytes are also hash-bound. This checks dependency source provenance, not merely
the version string in package.json.

The repository API returned 20 published advisories. The reviewed `@openzeppelin/contracts`
version ranges do not identify this v5.0.2 closure as affected. In particular the
[Base64 dirty-memory advisory](https://github.com/OpenZeppelin/openzeppelin-contracts/security/advisories/GHSA-9vx6-7xxf-x967)
is fixed in 5.0.2, and the later Bytes.lastIndexOf advisory starts at 5.2.0. The
legacy `openzeppelin-solidity` npm-package range in the ERC165Checker advisory is
not a reason to treat the source repository's historical package-name field as the
installed obsolete npm release: this closure is independently matched to tag 5.0.2,
and ERC165Checker is not among its compiled files.

No zero-vulnerability guarantee follows from a public-advisory review. ATP's uses of
SignatureChecker, Math, SafeERC20, ReentrancyGuard and inherited token/access code
still need their stated call/asset/authority assumptions and protocol verification.

## Reproduce

```powershell
python audit/v24-comprehensive-2026-09-18/dependencies/review_dependencies.py
```

With the cached public OpenZeppelin archive present, this command runs locally
without network requests. The script stops on a source-input mismatch; it records
unresolved calls/cycles rather than treating them as absent. Review the generated
JSON as well as the command exit code. Historical compiler/test manifests are not
overwritten by this lane.
