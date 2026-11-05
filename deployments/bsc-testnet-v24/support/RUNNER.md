# Offline serial runner: wallet12 or wallet12 plus script8

Status: **runner prepared; Solidity compilation/tests not executed**.
Updated 20 September 2026. The original wallet/test12 sources remain unchanged.

run_wallet_tests.py has two explicit modes:

| Selection | Required suites | Required tests | Frozen support sources | Selected artifacts |
|---|---:|---:|---:|---:|
| Default | Wallet test only | 12 | Wallet and test12 | 2 |
| --include-deployment-script | Wallet test and deployment-script test | 20 | Wallet, test12, script, test8 | 4 |

All selected Solidity hashes are pinned. Every expected parameterless test in
each exact suite must report Success. Matching a total count without the right
names and suite placement is insufficient. Results from one mode cannot satisfy
the other. The additional mode compiles the deployment script and tests its
internal guards/creation path; it never invokes its run() environment/broadcast
entry point. No Solidity source was changed by this runner update.

Read-only validation, safe while another compiler/prover owns the heavy slot:

    python -B deployments/bsc-testnet-v24/support/check_runner.py
    python -B deployments/bsc-testnet-v24/support/run_wallet_tests.py --check-only
    python -B deployments/bsc-testnet-v24/support/run_wallet_tests.py --check-only --include-deployment-script

check_runner.py parses Python syntax, checks selected source/test pins, validates
both mode selections/commands/artifact targets and rejects synthetic missing,
extra, misplaced, skipped, failed or malformed results and duplicate-key JSON.
It launches no external executable, compiler, test, prover, RPC or signer.
The command-generation checks construct argument arrays in memory only.

Only after the coordinator assigns the serial heavy slot, select one run:

    python -B deployments/bsc-testnet-v24/support/run_wallet_tests.py --execute --confirm-serial-slot --timeout-seconds 1200
    python -B deployments/bsc-testnet-v24/support/run_wallet_tests.py --execute --include-deployment-script --confirm-serial-slot --timeout-seconds 1200

The second command tests all 20 in one build; no separate wallet12 run is needed
if all 20 actually pass. These commands have **not** been executed in preparation.
The flag confirms the coordinator's global slot assignment. A shared Windows
lock prevents overlapping instances in either mode, but cannot lock unrelated
native/WSL runners. Forge uses one thread. Timeout is finite, default 1200 seconds
and configurable from 60 to 3600; version probes have 30-second limits. Cleanup targets
only the recorded process tree using taskkill /PID /T /F.

Each run creates support/runs/UTC without overwriting earlier evidence. The
runner snapshots the selected two/four Solidity files and all local library
Solidity into isolated inputs, preserving relative imports. Source/script roots
are empty; only the staged support test directory is selected. Dedicated output
and cache stay outside frozen inputs. The configuration preserves solc 0.8.24,
optimizer 500, viaIR, Cancun and IPFS/CBOR metadata; compiler-setting drift aborts.
RPC endpoints are absent, FFI is false and filesystem permissions are empty.

The child environment keeps only native tool/OS path variables and explicit
frozen Foundry settings. Repository/staged .env and user global Foundry config
cause rejection by presence without opening their contents. Inherited key,
RPC, account and Foundry overrides are removed. The runner uses forge test,
with no fork/account/script/broadcast execution command or CLI key argument.
Wallet12 uses only disposable public fixture keys with local vm.sign;
script8 uses fixture addresses without any signing or environment reads.

This is native offline-tool execution, **not an OS network namespace or
read-only mount**. No RPC/network operation is requested. Sources/imports,
configuration, runner, frozen inputs and Forge/solc/Python binaries are bound
before/after. Tests do not represent real testnet transactions or verification
of deployed runtime code.

Evidence includes the exact command, nonsecret environment overrides, versions,
source/tool/input manifests, stdout/stderr, selected compiler artifacts with
compressed/uncompressed hashes, compiler settings/source names and a complete
work archive of output/build-info/cache. Default mode requires artifacts for
the wallet and wallet test. Combined mode additionally requires artifacts for
DeployBscTestnetAuthorityWallets and DeployBscTestnetAuthorityWalletsTest.
Artifact metadata must identify the exact selected compilation target, expected
settings and only sources inside the frozen snapshot.

result.json begins INCOMPLETE_OR_FAILED. Missing/extra suite/test, non-Success
test, timeout, tool/parser error, changed inputs/binaries or evidence failure
cannot pass. Success is CONCRETE_12_TESTS_PASS or CONCRETE_20_TESTS_PASS according
to the explicit recorded mode. The final hash index is published before the
passing result, so a hard crash leaves an incomplete marker or detectable hash
mismatch. Verify artifact-hashes.json and the full result before using evidence.

The runner does not load the selected public owner or any real key. The selected
testnet context belongs to DEPLOYMENT_SCRIPT.md and the later deployment
workflow. Local passes establish only these concrete support cases, not
production-wallet readiness, actual signing/broadcast or ATP formal gates.
The helper remains **NOT_FOR_PRODUCTION**.

runner-preparation.json binds both prepared modes. The previous manifest is
preserved with its hash under preparation-history. The older root review binds
the former runner version; the updated runner must be reviewed for the scheduled
combined run. No historical compiler/test result has been overwritten.
