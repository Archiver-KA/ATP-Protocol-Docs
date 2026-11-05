# Runtime linkage verifier: bounded review and fixes

The final helper is ready for separately scheduled runtime readback within its stated
scope. This review performs no RPC, compiler, EVM, key access or signing, and does not
claim that any deployed address already matches its source.

Reviewed the source-qualified immutable maps against current ATP declarations and the
OpenZeppelin EIP712/ShortStrings dependencies, exact artifact/build-info linkage, patch
bounds and complete byte comparison. Slots are taken from the hash-bound compiler
output, resolved through its AST, required to be zero-filled 32-byte code regions,
and populated from explicit expected values. Metadata remains in the comparison.
Only ArbitrationCaseManager needs the seven inherited EIP712 values in this module
set. The retained support build test maps the helper owner to its three real slots.

Two evidence acceptance gaps were corrected:

- **Finalized block identity (low, fixed).** The original accepted an untyped timestamp
  and rechecked only the hash. Finalized and pinned block numbers/timestamps now require
  canonical uint256 RPC quantities, the hash must be a nonzero bytes32, and number/hash/
  timestamp must match on the canonical-height reread. Historical mode also rereads the
  original finalized head at its exact height. Same-hash changed-height/timestamp and
  malformed public field fixtures now reject before a runtime success is reported.
- **Local encoder provenance (low, fixed).** The original recorded the hash of the resolved
  `cast` binary but invoked the base helper's bare PATH command. Protocol mode now uses
  a bound absolute-path encoder, scrubbed environment, before/after binary/version
  bindings, per-call binary checks and strict bytes32 results. The scoped context restores
  the original helper after use. Helper-only mode still invokes no local encoder.

[20 local controls](runs/20260920T145914223398Z/result.json) passed with real subprocess
and URL operations forbidden. The result binds 46 source/tool/artifact inputs before
and after and retains the exact tested helper/tests/docs plus the [raw test log](runs/20260920T145914223398Z/fake-tests.txt).
Result SHA256: `70f8019e9ec51063a6a6190be3fd8a229a758602ea8fab613cf6264c2bddc6ef`.
The original verifier, tests, docs and preparation record remain under
`original-21c5ef2/`; the original evidence was not relabeled.

Final verifier SHA256:
`7bb8ba6eb5226fc20d1c70fff47b8585708409c2ae256d261a08d740847bac17`.
Final tests SHA256:
`87d5bb914bd215db203fff21dfb671b50c6b1e9172d15c96614b89498f98aa3d`.

Complete runtime matching trusts the selected compiler output and current-source
bindings; this helper does not rebuild the compiler or prove compiler correctness.
It does not establish constructor input/internal CREATE provenance, initialization
storage, role history, independent controllers, key availability, canary or soak.
RPC canonicality/finality remains an assumption about a consistent provider. No broad
protocol audit certification or real-deployment result follows from these fake controls.

## Separately retained execution

After the code was frozen, the coordinator executed helper-only finalized readback.
The retained [helper result](../../../../deployments/bsc-testnet-v24/helper-runtime-check-20260920.json)
has SHA256 `4b8b79bac946987b68c1d2ebc00b0bdafa8c64dfcee8621d246a107b4dc50c58`,
pins the final verifier `7bb8ba6e...`, and records `COMPLETE_RUNTIME_LINKAGE_PASS` for
three helpers at block `0x7e0836f`, hash
`0xef0aee197ff3b3654ad8b5fb80749a804601e8796b12486c076dd0b3b7b9f92e`.
This review read and hashed that public result but made no independent RPC request.
Its helper-only scope and the report's explicit provenance/storage/control limitations
remain unchanged; it is not a nineteen-module result.
