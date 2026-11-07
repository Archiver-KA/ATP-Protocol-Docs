# Vault43 completed-evidence review

Verified 20 September 2026 against the [completed result](../../source-proof-vault-replay/runs/20260920T141826865768Z/result.json).
Result SHA-256: f2d431c00129f14868dd556e4d276b57c2e5329e00cf50e4b51bc27112641e4d.

All 43 exact unit tests succeeded in the single expected suite: 31 nonempty
presence masks, five MAX singletons, one MAX five-leg distribution and six
two-Atom schedules with aggregate MAX. Raw stdout and summarized rows agree.

All 16 indexed evidence files verify. The 371 repository bindings, 364 frozen
inputs and three tool binaries agree before/after; both archives match retained
files, including all 408 work files. Current source drift is only the README
updated by the coordinator after the run; production and harness source match.

Both selected artifacts match the archived compiler output's ABI, metadata and
complete creation/runtime bytecode. All 35 compiler sources are accounted for:
six match frozen bytes exactly; 29 library files differ only by CRLF-to-LF
normalization. This normalization is explicitly listed in verification.json.
Compiler metadata and version output identify solc 0.8.24+commit.e11b9ed9;
optimizer 500, viaIR, Cancun and IPFS/CBOR metadata match the frozen configuration.

Compiler size warnings concern the large proof/test harnesses. Production Vault's
compiled runtime is 8,440 bytes. This is compiler-artifact evidence, not evidence
of a deployed Vault or production applicability of the oversized test harness.

The verifier's first two attempts had overstrict format expectations: the
build-info long-version field contains only 0.8.24, and libraries are newline
normalized in compiler input. Those failed review attempts are preserved;
the final verifier validates the actual commit through metadata/version output
and rejects any source difference beyond the recorded newline normalization.
No underlying execution evidence was changed.

This is a fresh integrity review by the original preparation author, not an
external audit or compiler rebuild. Exact-token/forwarding-actor assumptions,
fixed finite cases, one token/config and two-Atom bounds remain. No symbolic
unknown, arbitrary-N property or deployed-code requirement becomes proved.
The review launched no compiler, EVM test, solver or network operation.
