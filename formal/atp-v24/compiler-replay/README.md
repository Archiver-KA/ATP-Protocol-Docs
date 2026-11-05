# F24-8 exact compiler replay

This runner checks a frozen Foundry compiler-input envelope and its explicitly derived
standard JSON through the pinned Linux solc 0.8.24 executable without changing optimizer,
via-IR, EVM, metadata, output-selection or source settings. The
candidate includes 67 compiler source units and 16 selected deployment modules. A successful
result is artifact-reproduction evidence, not proof of compiler correctness or deployed behavior.

[candidate.json](candidate.json) freezes the compiler binary, original Foundry envelope, static
build-info, v2.4 verification manifest and tuple-aware source/ABI map. The compiler pin is
`fb03a29a517452b9f12bcf459ef37d0a543765bb3bbc911e70a87d6a37c30d5f`.
The exact input pin is `f6c312fc1220bb85cb7690b49baf8e3ff51bc910bcc9cfb20058587658ab17ff`.

## Observed result

The [derived replay](runs/20260918T072209267107Z/result.json) compiled successfully and reproduced
complete creation bytecode, runtime bytecode (including CBOR), and raw metadata for **16/16 modules**
against both retained static build-info and production artifacts. Compiler errors: zero; all
source IDs and compiler contract keys match; before/after input drift: none. See
[REPLAY_STATUS.md](REPLAY_STATUS.md) for exact hashes and the bounded conclusion.

The original strict comparison remains **FAILED_OR_INCOMPLETE**, because it requires ABI array
ordering and optional-field presence to be identical. [Separate diagnostics](diagnostics/20260918T072209267107Z.json)
show all 16 ABI differences consist solely of permutations of identical complete entries,
with multiplicity preserved. There are no changed or omitted ABI fields within entries.
For IntentValidator, ProtocolConfigRegistry and SessionExecutor, native solc emits
`immutableReferences: {}` while both retained representations omit the field. All other
immutable-reference fields match exactly. These differences are retained; no `canonical.json`
success pointer was created. The narrower bytecode/raw-metadata reproduction claim is supported
even though strict serialization equality fails.

## Original envelope and derived payload

The original raw replay [failed](runs/20260918T071402010474Z/result.json): solc exited zero
but returned a JSON error for unknown root key `allowPaths`. No contracts were produced.
That run, raw input, stdout and diagnostics remain unchanged; it is not a successful replay.

The installed Forge identifies as 1.5.1, commit `b0a9dd9ceda36f63e2326ce530c10e6916f4b8a2`.
Its published lockfile identifies foundry-compilers 0.19.6. Inspection of that version shows
`SolcVersionedInput` flattens `version`, `SolcInput` and `CliSettings`, while compilation sends
only `input.input` to solc. [Solc 0.8.24 checks four permitted root keys](https://github.com/ethereum/solidity/blob/v0.8.24/libsolidity/interface/StandardCompiler.cpp#L375-L379):
language, sources, settings and auxiliaryInput. The version-specific [Foundry driver](https://github.com/foundry-rs/compilers/blob/v0.19.6/crates/compilers/src/compilers/solc/mod.rs#L53-L67)
handles version and CLI fields separately. Public source bytes, retrieval times and hashes are
retained under [schema-sources](schema-sources/retrieval.json). This is published-source
inspection associated with the reported installed version, not a reproducible Forge build proof.

[derive_input.py](derive_input.py) removes exactly these recorded envelope fields:

- `version: "0.8.24"`: selection metadata; executable version and binary hash are separately pinned.
- `allowPaths: ["C:/Sinera/ATP", "C:/Sinera/ATP/lib"]`: CLI filesystem access list.
- `basePath: "C:/Sinera/ATP"`: CLI filesystem base directory.
- `includePaths: ["C:/Sinera/ATP"]`: CLI import search paths.

The latter three flags are not passed to the isolated replay. All 67 units contain literal
source text; all 167 retained AST import edges resolve into that same embedded set, with
source locations and AST target IDs checked. There are no source URLs. The source-bound AST
provides the preflight closure check; fresh compilation checks acceptance independently.

The derived payload is
[input.solc-standard-json.json](derived-standard-json/input.solc-standard-json.json), SHA256
`70330c19d4e90c1ab36395c4b2e279a22179cd281ed3da2687c76a9d99d3a43f`.
The original raw JSON value lexemes for language, sources and settings are copied byte-for-byte;
only the enclosing root members and separators differ. [extraction.json](derived-standard-json/extraction.json)
records both hashes, all removed values, retained value hashes and the import closure. It is
explicitly **derived standard JSON**, not an assertion about exact historical stdin whitespace.
The runner independently re-derives these bytes before execution and binds extraction evidence
before and after execution. The original envelope is captured alongside the derived input.

## Modes and scheduling

Run from `C:\Sinera\ATP`:

```powershell
python formal/atp-v24/compiler-replay/replay.py --validate-only
python formal/atp-v24/compiler-replay/test_comparison.py
python formal/atp-v24/compiler-replay/replay.py --preflight
python formal/atp-v24/compiler-replay/replay.py --validate-only --derived-standard-json
```

`--validate-only` reads and compares local files; it does not invoke WSL or the compiler.
The tests exercise only synthetic comparison inputs. `--preflight` executes solc `--version`
inside the intended isolation and limits, but does not compile.

Only after the root has verified that the heavy-job slot is free:

```powershell
python formal/atp-v24/compiler-replay/replay.py --run --confirm-serial-slot --derived-standard-json
```

The scheduling flag is an explicit caller assertion; it does not inspect unrelated processes.
Do not infer that another job stopped from a stale status file or an observation timeout.

Each mode writes a new timestamped directory. Failed attempts and partial raw outputs remain
available; no earlier result is overwritten. `canonical.json` is written only after actual
compilation, all exact comparisons, and all before/after binding checks succeed. There is no
automatic rerun, parameter weakening, metadata normalization, or fallback compiler.

## Isolation and resources

The controller invokes Ubuntu as the existing `orina` user, clears the Linux environment with
`env -i`, and enters `unshare --user --map-root-user --net`. Mapping root inside that new user
namespace does not select the host root account. Only the loopback interface is allowed in the
new network namespace. No hosted compiler, RPC or source upload is used.

The captured Bash wrapper sets `RLIMIT_AS` to 2,621,440 KiB (2.5 GiB), disables core dumps,
limits CPU time to 3,600 seconds, and wraps compilation in a 3,600-second wall timeout with
a 10-second termination grace. This is a per-process virtual-address-space cap, not a WSL-wide
cgroup or aggregate RSS limit. No second heavy job is scheduled by this runner.

The run records Linux UID/GID maps, namespace identity, interfaces, routes, resource limits,
version output, wrapper and supervisor status, and a sanitized environment. The Windows
controller passes only operating-system/path/temp environment names to WSL; Linux environment
clearing occurs before namespace entry. The compiler binary is copied and hash-checked inside
the isolated run directory. Its working directory is that run directory; all Solidity source
content is already embedded in the frozen input.

## Exact comparisons and evidence

For every selected module, [comparison.py](comparison.py) compares replayed fields against both
the retained static compiler contract and the mapped production artifact:

- Complete creation and runtime bytecode, including CBOR metadata and immutable placeholder bytes.
- Raw metadata string, with exact string equality.
- ABI JSON tree, including tuple components, entry ordering and optional-field presence.
- Immutable offsets, method identifiers, creation/runtime link references and source maps.

Only the optional `0x` transport prefix on bytecode is decoded. No trailer bytes are stripped,
immutable regions zeroed, metadata reconstructed or mismatching ABI fields repaired. An absent
immutable-reference field differs from an empty object. A missing ABI `outputs` field differs
from `outputs: []`. Such representation differences are retained as differences for review.

Raw compiler stdout and stderr are separate files. Timeout diagnostics and WSL diagnostics have
their own files. Compiler exit code is captured when its child shell observes normal completion;
if timeout/signal termination prevents that observation, the missing compiler status is not
invented. The timeout and WSL exit codes remain recorded. Nonzero exit, malformed JSON, compiler
errors, a missing module or any required field mismatch prevents a successful canonical result.

The exact input, binary, controller/helper snapshots, reference field snapshots, source hashes
before/after, complete raw output, diagnostics and detailed per-module comparisons are retained.
All controller/reference/source bindings must remain unchanged; captured inputs are also checked
after execution. A WSL supervisor that exceeds its observation deadline is reported incomplete
with the owned PID for follow-up, never automatically restarted or declared terminated.

The 14 pure comparison tests reject bytecode/CBOR changes, raw metadata edits, tuple changes,
optional-field differences, immutable offsets, selectors, source maps, link references and
unresolved bytecode placeholders. They do not establish an actual replay result.

## Limits

No constructor argument encoding or constructor execution is validated here. These are compiler
templates: immutable deployment substitution, deployed runtime identity, chain/nonce/address
readback and BSC testnet canaries require separate deployment evidence. A compiler replay does
not prove protocol authorization, accounting, liveness, EVM refinement, or absence of bugs.
