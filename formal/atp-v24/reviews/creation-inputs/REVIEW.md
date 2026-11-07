# Independent offline review of CREATE input linkage

Reviewed `deployments/bsc-testnet-v24/check_creation_inputs.py` at SHA256
`40376a709c850e24d954a0d4349189e564f40bb08fdc0c51007e1d4b0766405c`.
No blocking issue was found within this checker's stated offline scope.

All 11 author controls and 6 independent controls passed. The run is
`runs/20260920T150525565607Z/result.json`, SHA256
`54369707dc395f31ddf248579947ecaeaa0a90f7d9529b8f804d80eafb691e50`.
Checker, tests, documentation, imported validators, both deployment scripts and all
mapped module sources were hashed before and after the run; all were unchanged.

The constructor mapping was compared directly with `DeployATP._deploy` and the
current constructor declarations. All fifteen outer CREATEs use the correct
order, static ABI types and arguments, including temporary broadcaster admin roles,
Seller-selected recipients, authority ordering, token supply and module backlinks.
`SessionExecutorFactory` constructs one `SessionExecutor` with no arguments;
the nonce-1 address formula is consistent with the pinned factory source.

RLP handling covers nonce zero, the one-byte/high-bit boundary and the complete
reviewed uint64 nonce domain. Interspersed CALLs consume broadcaster nonces;
using a CREATE ordinal instead of the transaction nonce is rejected. A manifest
using internal factory nonce zero is rejected.

The checker uses complete creation bytecode followed by the exact static
constructor encoding. It compares artifact ABI and bytecode against bound full
compiler output and source inputs through the existing loader. Independent
protocol fixtures exercised all fifteen outer creations and rejected every altered
constructor/opcode, trailing byte and truncation. Changed constructor integer width
and empty internal implementation creation bytecode were also rejected. The author's
real helper regression additionally checked retained compiler artifacts and public
simulation inputs, including opcode, metadata and constructor mutations.

The test wrapper prohibited network calls and secret-file reads, and allowed only
local `cast --version` and `cast keccak` over public hex as subprocesses. It ran no
compiler, EVM, signing or broadcast operation. The protocol fixtures deliberately
use fake artifacts and a fake hash for acceptance controls; they establish no
compiler or EVM execution claim.

The output and documentation correctly preserve the evidence boundary: a passed
simulation report remains simulation evidence. A supplied broadcast report is not
independently authenticated against the chain by this checker. Non-creation CALL
calldata/state correctness, receipt finality, internal CREATE execution traces and
live runtime equivalence remain separate gates. The internal implementation record
is explicitly `ADDRESS_FORMULA_ONLY_NO_INTERNAL_TRACE`.

Reproduce the bounded controls from the workspace root:

```powershell
python -B formal/atp-v24/reviews/creation-inputs/review_creation.py
```
