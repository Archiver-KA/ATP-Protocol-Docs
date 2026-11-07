# Scheduled offline concrete replay

Status: **PREPARED_NOT_COMPILED_OR_EXECUTED**. No source-proof verdict is changed.
The root coordinator must reserve the heavy execution slot before running.
This preparation did not invoke Forge, solc, an EVM test or a solver.

Read-only checks:

    python -B formal/atp-v24/source-proof-vault-replay/check_runner.py
    python -B formal/atp-v24/source-proof-vault-replay/run_replay.py --check-only

Execute only when the coordinator has reserved the serial slot:

    python -B formal/atp-v24/source-proof-vault-replay/run_replay.py --execute --confirm-serial-slot --timeout-seconds 1200

The timeout is finite, between 60 and 3600 seconds. The runner uses one native
Windows Forge thread. Its local lock prevents another instance of this runner;
it is not a global lock against the other Windows/WSL proof lanes.

The expected suite is exactly:

    formal/atp-v24/source-proof-vault-replay/EscrowVaultV24ConcreteReplay.t.sol:EscrowVaultV24ConcreteReplay

All 43 pinned test names must individually report Success. Extra, missing,
skipped, failed or malformed results and duplicate JSON keys are rejected.
The case manifest is independently reconstructed and compared with each
parameterless wrapper's single predicate call. Base, wrapper and case
manifest hashes are pinned.

## Build and evidence boundaries

The runner freezes only the two formal Solidity files, current src/lib Solidity
files and remappings into its run directory. Empty source/script roots and the
selected test directory exclude unrelated scripts, tests and formal harnesses.
The frozen configuration uses local solc 0.8.24, optimizer 500, viaIR, Cancun,
IPFS metadata, CBOR and build-info; FFI is disabled and filesystem permissions
are empty. Repository .env or user global Foundry configuration is rejected by
presence, without opening or printing contents.

The scrubbed environment retains only ordinary native tool/OS path variables.
Only local Forge test and tool version probes are requested. There is no
RPC, real key, broadcast or deployment operation. Foundry offline mode is
**not an operating-system network sandbox**.

Each run binds repository inputs, runner/supporting Python, root configuration,
effective frozen inputs and Forge/solc/Python binaries before and after.
It archives frozen inputs, all compiler output/build-info/cache, selected
replay and production Vault artifacts, stdout/stderr, versions, exact command
and nonsecret environment overrides. Artifact metadata must match the selected
compiler/settings/compilation targets and import only frozen sources.
Runtime and creation bytecode must exist.

The result begins as INCOMPLETE_OR_FAILED. Timeout, tool/parser failure,
changed inputs/binaries or evidence failure cannot yield a pass. Cleanup targets
only the launched process tree. The final hash index is published before a
passing result; interruption between writes leaves an incomplete result or
detectable binding mismatch. External hard kill/power failure cannot guarantee
complete logs.

CONCRETE_43_CASES_PASS, if actually produced, establishes only the listed finite
cases under unchanged base assumptions. It does not close symbolic unknowns,
establish arbitrary uint256 distributions or lift two-Atom results to
arbitrary transaction counts. Retained formal verdicts remain unchanged.

The runner is adapted from the prepared support-wallet runner, SHA-256
884057a56b4bc0966db0005dc8c42df745c200beafc5518f52f367e54d1f3f55.
It is self-contained and does not load/modify that runner during execution.
