# F24-8 compiler replay result

**The documented derived standard JSON reproduces all 16 selected modules' complete creation
bytecode, runtime bytecode and raw metadata exactly.** This holds independently against both
the retained static build-info and mapped production artifacts. Source maps, method identifiers
and creation/runtime link references also match for every module.

The process ended normally: compiler, timeout wrapper and WSL exit codes are all zero;
there are no compiler error diagnostics. All 67 source IDs and the complete compiler contract
key set match the retained output. All source, reference, runner and captured-input hashes
remained unchanged during the run. Execution used Ubuntu's existing `orina` account, `env -i`,
new user/network namespaces, loopback only, and a 2,684,354,560-byte address-space limit.

Evidence: [result.json](runs/20260918T072209267107Z/result.json),
[comparison.json](runs/20260918T072209267107Z/comparison.json),
[raw compiler output](runs/20260918T072209267107Z/compiler-output.json.raw).

| Evidence | SHA256 |
| --- | --- |
| Derived run result | `5d370ca9a99197c70bf8626c6c4f71c2cf8f527721e48663d1a8a28e46fb8282` |
| Strict comparison | `6ae505a8b70561fe4bbbb99fe4da96b1d325d189fbd03941d55a551cfe239f1b` |
| Raw compiler output | `cae86e12a52ee7006a715ecb01b21a17e7be117a533ea27c208b8fbcca00d2b4` |
| Mismatch diagnostics | `7fdfd470251f094e4386d435c23dad28d451a69fedcb610ab3c89a9d4a02f9d8` |
| Linux solc 0.8.24 binary | `fb03a29a517452b9f12bcf459ef37d0a543765bb3bbc911e70a87d6a37c30d5f` |
| Original Foundry envelope | `f6c312fc1220bb85cb7690b49baf8e3ff51bc910bcc9cfb20058587658ab17ff` |
| Derived standard JSON | `70330c19d4e90c1ab36395c4b2e279a22179cd281ed3da2687c76a9d99d3a43f` |
| Extraction evidence | `4d3a5dbc8a99f6b216d36844a32207f1daf2a735a9fc739497b0b0f9b9fe6e01` |

## Preserved strict failures and classification

1. The [original raw envelope replay](runs/20260918T071402010474Z/result.json) failed because
   its non-standard top-level `allowPaths` key was rejected. The original envelope also has
   `version`, `basePath` and `includePaths`, which are Foundry driver fields. Its bytes were
   not edited. [Extraction evidence](derived-standard-json/extraction.json) records all four
   removed names and values; all language/source/settings JSON value lexemes remain byte-identical.
2. The derived replay's strict aggregate status remains `FAILED_OR_INCOMPLETE`, because the
   comparator requires exact ABI array order and optional-field presence. All 16 native ABI
   arrays have a different order from the retained Foundry representations. The separate
   [diagnostic](diagnostics/20260918T072209267107Z.json) matches **every complete entry**, including
   tuple components, outputs, internalType, indexed flags and every other optional field,
   preserving duplicate multiplicity. There are zero unmatched entries on either side;
   the difference is entry order only, not omission of empty outputs or changed internalType.
3. Native solc emits an empty `immutableReferences` object for IntentValidator,
   ProtocolConfigRegistry and SessionExecutor; both retained representations omit it.
   Their exact creation/runtime bytes still match. For the other 13 modules,
   immutable-reference values and field presence match exactly.

`diagnose_replay.py` only reads the preserved evidence, writes a distinct diagnostic, and
checks that its inputs remain unchanged. It does not normalize or rewrite compiler output,
alter the original comparator, upgrade its status, or create a successful canonical pointer.
The strict comparator has 14 passing pure positive/negative controls; the extraction helper
has six passing controls for duplicate JSON keys, unexpected driver fields/values, unembedded
imports, and exact retained value bytes. These checks do not prove compiler correctness.

## Scope limits

The derived payload corresponds to the standard input values inside Foundry's documented
SolcVersionedInput envelope. It is not a claim to have recovered exact historical stdin
whitespace or proved the installed Forge binary from source. Compiler replay establishes
artifact reproduction for the pinned input, settings and executable. It does not establish
compiler correctness, whole-protocol safety, constructor execution, deployment substitution
of immutables, onchain runtime identity, live addresses, or end-to-end EVM refinement.

No production source or production artifact was modified. Both compile attempts and all
failed preflights remain preserved. No compiler job remains running from this task.
