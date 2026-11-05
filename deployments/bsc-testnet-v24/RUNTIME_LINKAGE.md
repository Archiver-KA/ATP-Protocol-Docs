# Complete runtime linkage: helpers first, then ATP

Status: **HELPER_RUNTIME_CHECKED; PROTOCOL_EIP712_MAPPING_CORRECTED_AND_OFFLINE_CHECKED**,
20 September 2026. The original helper result is `helper-runtime-check-20260920.json`.
The first protocol attempt, `protocol-runtime-check-20260920.json`, remains a failed
report: the verifier omitted SIN's inherited ERC20Permit EIP712 immutables. The
correction and offline evidence are recorded in
`formal/atp-v24/reviews/runtime-sin-immutables/`; a fresh online protocol check is
still required after this correction. The tool is verify_runtime_linkage.py. It imports only the
existing public state verifier's parsing, local encoding/hash and read-only RPC
helpers. It does not load real keys, call a signer, submit transactions or compile.

Two independent scopes are supported:

- Helper-only: exactly three authority wallets. No ATP deployment manifest or
  protocol public inputs are required, so this can run immediately after helper
  deployment and finalization, before the main protocol simulation.
- Protocol: the same helper three plus all sixteen modules from the existing
  deployment-manifest schema. Both --inputs and --manifest are required.
  This temporary testnet configuration requires the three helper addresses to
  equal the three procedural authorities and the ordered three committee seats.

## Public inputs

The helper manifest uses exactly the fields in helper-runtime-manifest.example.json.
Populate its three addresses and block interval from successful public receipts,
with the already selected owner and separate broadcaster. Never copy a secret
loader file or key into this manifest. It is intentionally separate from any
driver diagnostic JSON. Zero/null placeholders in the example fail validation.

The compiler bundle uses runtime-artifact-bundle.example.json. Its helper entry
points to one reviewed wallet artifact and matching full build-info, reused for
the three owner-identical instances. In helper-only mode, modules may be empty.
For protocol mode, modules must contain all sixteen existing module names, each
with the same four-field artifact/build-info binding record.

Each record contains artifact, artifactSHA256, buildInfo and buildInfoSHA256.
Paths are absolute workspace paths or relative to the bundle file, and must name
JSON files inside this workspace. Hashes are exact lowercase SHA-256 values.
A record may reuse the same full build-info file for many module artifacts.
Populate those bindings from the driver's exact frozen compilation outputs,
not unrelated historical output directories.

Full build-info must include compiler input/output and source AST. Header-only
Foundry build-info is rejected. The completed native support20 run demonstrates
the required shape with build_info=true under pinned Forge 1.5.1 and solc0.8.24.
The driver must inspect the resulting schema rather than assume every historical
Foundry build-info has it. No optimizer, viaIR or metadata change is needed.

## Scheduled commands

Prepare expected helper runtimes without RPC:

    python -B deployments/bsc-testnet-v24/verify_runtime_linkage.py --helpers <public-helper-manifest.json> --artifacts <public-artifact-bundle.json> --offline --output <new-helper-runtime-plan.json>

Verify helpers at a fresh finalized chain-97 block:

    python -B deployments/bsc-testnet-v24/verify_runtime_linkage.py --helpers <public-helper-manifest.json> --artifacts <public-artifact-bundle.json> --output <new-helper-runtime-check.json>

Verify all nineteen after protocol deployment:

    python -B deployments/bsc-testnet-v24/verify_runtime_linkage.py --helpers <public-helper-manifest.json> --artifacts <public-artifact-bundle.json> --inputs <public-inputs.json> --manifest <deployment-manifest.json> --output <new-protocol-runtime-check.json>

Online mode uses BSC_TESTNET_RPC_URL from the future invocation environment.
The endpoint is not included in output. There is no CLI private-key option.
An optional --block must be no later than the observed finalized head and no
earlier than the completed deployment interval. Block number and timestamp must
be canonical bounded RPC quantities and block hash must be a nonzero bytes32.
The pinned block's number, hash and timestamp are checked again after all code
reads; historical-block mode also rechecks the observed finalized head at its
exact height. Chain ID is rechecked. Every output path must be new.

--offline makes no RPC calls. Protocol offline mode can invoke the existing
local cast encoder for Keccak only. Its absolute resolved path, version and hash
are bound before/after, each call uses that same path with a scrubbed environment,
and binary changes or non-bytes32 output reject. Helper-only mode uses no encoder.
Offline output is OFFLINE_EXPECTED_RUNTIME_PREPARED, never an on-chain pass.
Online success is COMPLETE_RUNTIME_LINKAGE_PASS for the recorded scope.

## What is compared

For each selected artifact, the tool checks its SHA-256, matching full build-info,
compiler commit/settings, ABI, metadata and complete creation/runtime templates.
Build inputs must match current repository Solidity bytes, allowing only explicitly
recorded CRLF-to-LF normalization. Source/artifact/tool/public-input hashes are
rechecked before success. The tool does not rebuild solc or prove compiler correctness.

Compiler immutable reference IDs are resolved through the actual compiled source
AST to source-qualified contract/declaration names. Only reviewed declarations are
accepted. Slots must be 32-byte zero placeholders inside executable code, outside
the complete CBOR tail, with no overlap. Unknown IDs/declarations, wrong widths,
unresolved library links, incomplete AST or settings drift fail closed.

Expected values come from public helper ownership, module addresses, authority
inputs and locally recomputed committee/profile hashes. Both EIP712 inheritors
have seven explicit inherited OpenZeppelin values: cached domain separator,
chain ID97, cachedThis equal to the corresponding contract address, name/version
hashes and the two ShortStrings. ArbitrationCaseManager uses ATP / 2.4.0;
SIN calls ERC20Permit("Sinera"), which calls EIP712("Sinera", "1"). SIN's domain
version is therefore "1", independently of its VERSION getter. Factory implementation must be the manifest's
SessionExecutor address. All other declared runtime immutables have explicit maps.

After these exact values are inserted, every observed byte must equal the
complete expected runtime. There is no wildcard mask, metadata stripping,
prefix-only matching or getter-derived substitution. An opcode, immutable or
CBOR byte change fails verification.

## Checks and remaining limits

Twenty-two Python checks passed after the SIN mapping correction. They cover valid patching,
changed opcode/immutable/metadata/length rejection, unknown AST/slot cases,
all sixteen module maps against actual frozen artifact AST references, both EIP712
constructor domains, helper schema independence,
incomplete bundles, finalized fake-RPC checks and reorg/wrong-chain rejection.
Additional controls reject malformed public block fields, changed height/timestamp
under the same claimed hash, changed finalized-head identity in historical mode,
and invalid quantities. Encoder controls verify absolute path/environment binding,
binary-change and invalid-output rejection, and restoration of the original encoder.
One read-only integration check consumed the completed frozen support20 build:
its real wallet AST maps one owner declaration to three immutable slots, and
the complete runtime template is 1,200 bytes. No compiler or EVM was rerun.
The protocol integration check additionally consumes the actual frozen protocol
build, requires exact equality between each module's expected declaration map
and its compiled immutable-reference names, and retains every metadata byte.
Removing any of SIN's seven expected declarations fails closed; changing any of
their encoded values cannot match the correctly patched complete runtime.

The helper owner remains one effective controller for all three seats.
Runtime identity does not prove private-key availability, actual owner control,
role state, storage initialization, receipts/nonce completeness, constructor
transaction input or internal CREATE provenance. Those remain separate checks.
The optional outer-CREATE constructor-input check was deliberately left out of
this bounded verifier; no transaction provenance claim is implied.
