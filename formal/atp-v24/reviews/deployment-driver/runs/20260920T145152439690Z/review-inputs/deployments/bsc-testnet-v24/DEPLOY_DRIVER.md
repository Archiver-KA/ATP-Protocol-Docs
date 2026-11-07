# Testnet deployment driver — prepared for review, not yet exercised on RPC

`deploy_driver.py` separates the three authority-wallet CREATEs from the ATP deployment's
15 outer CREATEs and factory-created SessionExecutor (16 protocol modules). It does not modify
the production script, sources or support contracts. It never unpauses Core.

Use the existing `.audit-tools/slither-venv/Scripts/python.exe` for both preparation and later
execution: that environment already supplies `eth_account`. No package installation is performed.
The selected private key is derived locally and must yield the public delegate address. Only
explicit `simulate` or `broadcast` opens the already-authorized local credential file; only
`SMOKE_AI_DELEGATE_PRIVATE_KEY` and `BSC_TESTNET_RPC_URL` are selected. Credentials are passed to
Forge through its child environment, never through its CLI or a parent-environment update.

Preparation examples (no secret read, RPC, compilation or simulation):

```powershell
.audit-tools/slither-venv/Scripts/python.exe deployments/bsc-testnet-v24/deploy_driver.py --stage helpers
.audit-tools/slither-venv/Scripts/python.exe deployments/bsc-testnet-v24/deploy_driver.py --stage protocol
```

Protocol preparation can retain unresolved input placeholders. Execution requires a newly prepared
stage with a resolved top-level `public-inputs.json`, using `--inputs` during preparation. Existing
deployment validators must accept it; all chosen admin/recipient fields must match the Seller plan.
The three authority addresses must also be the three award seats. Live preflight verifies their
reviewed runtime hashes, immutable owner and chain getter, plus reviewed token runtimes/decimals.
Resolve these addresses and hashes from the successful finalized helper readback; do not substitute
predicted addresses for deployed-code evidence.

Later, only after the coordinator schedules the heavy slot and reviews this driver:

```powershell
.audit-tools/slither-venv/Scripts/python.exe deployments/bsc-testnet-v24/deploy_driver.py --mode simulate --prepared <private-stage-directory>
.audit-tools/slither-venv/Scripts/python.exe deployments/bsc-testnet-v24/deploy_driver.py --mode broadcast --prepared <private-stage-directory> --simulation <public-simulation-json> --review-sha256 <reviewed-file-sha256>
```

The broadcast command is explicit attestation that the identified successful simulation was reviewed.
It rechecks sources/config/tools, chain97, signer, pending/latest nonce and current balance, then runs
another dry run and compares complete typed transaction bodies **before sending**. Gas price is fixed
to the reviewed value; a higher current quote or changed nonce requires a new simulation/review.
The subsequent `forge script --broadcast` invocation reruns the script. Its transaction bodies are
compared again after submission; the driver does not mechanically constrain the exact signed bytes
before transmission. The current scripts derive those bodies from the bound inputs, chain ID and
nonce, but this boundary still trusts the pinned Forge execution and unchanged script behavior.
`--slow` requires each previous transaction to succeed before the next send. The driver offers no
`--resume`, `--skip-simulation`, private-key CLI flag, FFI or retry switch.

Sources, generated configuration and native Forge/cast/solc are copied and hash-bound under ignored
`.audit-tools/testnet-deployment-v24`. The prepared interpreter binary is also bound; address derivation
still trusts its existing `eth_account` dependencies. Snapshots are checked against the original source
bytes and again before/after execution. These checks do not provide an OS sandbox against a malicious
local administrator. The workspace need not have `.git`: the exact `.audit-tools/` ignore rule without
exceptions is required, and Git's own ignore check is additionally required when `.git` exists.

Raw stdout/stderr, provider traces, Foundry artifacts, caches and compiled outputs remain private in
that directory. Public `driver-evidence` JSON is rebuilt from checked numeric/address/hex transaction
and receipt fields. It includes nonce, gas limits/prices/actual gas, CREATE initcode/constructor data,
addresses, hashes and block identities. Untrusted artifact prose, argument strings and raw logs are not
copied. A final guard refuses public output containing the runtime key or RPC credential string.

A persistent cross-stage guard and per-stage attempted marker are written before any possible send.
Any process failure, partial transaction set, timeout, receipt failure or readback error leaves the guard
in place. **Do not clear it or create a replacement stage to retry blindly.** Reconcile receipts, actual
nonce, deployed code, roles and remaining transactions first; recovery is a separate reviewed operation.
Successful completion retains the guard in the completed attempt's private evidence. Timeout handling
terminates the owned Windows process tree; it cannot undo already submitted transactions.

The driver waits for finalized canonical successful receipts and compares mined transaction bodies.
Helpers additionally receive finalized owner/code/chain readback. Protocol success deliberately remains
`BROADCAST_RECEIPTS_CONFIRMED_READBACK_PENDING`: run the existing `verify_deployment.py` and
`verify_role_history.py` gates, source/runtime/constructor checks, and canary/soak before governance
unpauses creation. SessionExecutor internal-CREATE provenance is part of that separate readback work.

Current limits: actual Foundry broadcast-artifact shape, native staging/build behavior, provider finality,
gas sufficiency and all real simulation/broadcast paths still require execution evidence. Schema or gas
differences fail closed. Another process using the same signer can still race the last nonce check;
coordinate exclusive broadcaster use. Helper/runtime matching is not a proof of independent controllers:
all three temporary test wallets intentionally have one Seller owner.

Fake-only boundary checks:

```powershell
python -m unittest discover -s deployments/bsc-testnet-v24 -p test_deploy_driver.py -v
```
