# Deployment driver: independent scoped review

Reviewed on 20 September 2026. No remaining blocking issue was found in the reviewed
local acceptance logic after the corrections below. This is not a deployment approval,
a runtime/source equivalence result or a whole-protocol security certification.

The [retained fake-only result](runs/20260920T145152439690Z/result.json) records all
25 authored tests passing, seven additional acceptance controls matching, and both
final hardenings independently verified. SHA256:
`3860879be7507e46c6be24f4a94fad05e6d3842c72b8ae256a10cdff837745e9`.
The [test log](runs/20260920T145152439690Z/fake-tests.txt), exact reviewed source bytes,
and before/after hashes are retained beside the result. The review globally forbids real
credential reads, signer derivation, process execution, URL access and sleeping while
running these tests. It performs no Forge, compiler, RPC or signing operation.

## Confirmed findings and corrections

1. **Medium, fixed — incomplete mined identity consistency.** The earlier
   `confirmed_receipts` accepted a transaction response without requiring its own hash,
   block hash/height and transaction index to match the requested hash and receipt.
   Receipt sender/target, CALL-versus-CREATE identity and block transaction membership
   were also incomplete. An inconsistent provider response could therefore pass the
   evidence check. The final revision binds these fields, checks canonical block height,
   hash and transaction membership/index, and rechecks receipt blocks at finality. Helper
   readback checks its finalized block before publishing. Positive CREATE/CALL fixtures
   and negative identity/reorganization fixtures exercise this correction. No allegation
   of an actual provider response or on-chain failure is made.
2. **Low, fixed — plan-controlled path validated after inventory.** A modified private
   plan could select a repository file for hashing before the public-input path policy
   rejected it. `prepared_inputs_path` now enforces helper `None`, or a canonical relative
   top-level deployment JSON path, before repository inventory. Negative tests prohibit
   inventory/hash access for invalid paths. The legitimate helper simulation with no
   input path was unaffected.
3. **Low, fixed — inconsistent legacy effective gas price accepted.** The driver forces
   legacy transactions, but originally accepted a receipt price lower than the mined
   transaction's gas price. It now requires equality; both lower and higher fake prices
   reject. This concerns evidence consistency, not an observed fee loss.

## Reviewed boundaries

Default preparation does not load credentials or use the network. Explicit execution
selects only the delegate key and RPC endpoint; the expected delegate is derived locally.
The child environment is scrubbed and receives the selected values without changing the
parent environment or including them in the Forge command line. Raw logs/artifacts remain
in the ignored private directory. Public evidence is reconstructed from validated fields,
then screened for the selected credentials; generic provider/library exceptions are not
printed. Public `Stop` diagnostics are fixed literals in this reviewed revision.

Source/configuration/tool snapshots are compared before and after use. Transaction
projection requires chain 97, the expected sender, consecutive nonces, zero value, fixed
gas price, exact creation names/order and calls to created modules. Broadcast requires a
matching reviewed simulation hash and private success record, fresh preflight, a second
dry run and a persistent attempt guard. Failed/partial attempts retain the guard and
have no automatic resume or retry. The driver does not unpause Core.

The second dry run and the subsequent `forge script --broadcast` are separate script
executions. Their bodies are compared before and after submission respectively; this
does not mechanically constrain every signed byte before transmission. The current
scripts derive bodies from bound public inputs, chain ID and nonce, with no timing or
oracle input. The [driver documentation](../../../../deployments/bsc-testnet-v24/DEPLOY_DRIVER.md)
now states this boundary explicitly. Native Forge, local Python packages, the operating
system and a consistent RPC remain trusted dependencies. Another signer process can race
the final nonce check. A later run must establish actual artifact shape, compiler output,
constructor/runtime linkage, mined receipts and finalized state under its own bindings.

The coordinator separately reported a helper-only simulation of the previous revision.
This review did not execute or independently validate that simulation. Changes to the
driver invalidate that revision's prepared plan for execution; prepare and review a
fresh stage. Protocol runtime/state, role history, internal SessionExecutor creation,
canary/soak and governance unpause remain separate gates.

## Final reviewed bytes

| File | SHA256 |
| --- | --- |
| `deploy_driver.py` | `a53d908ef541973d9ff073f0b26517964e42cb65dcca3fc09e70cdf71d606026` |
| `test_deploy_driver.py` | `a4f723e0dba643c88ecf3f70c517b6f319fb6e577d1d1458140a98edb476e149` |
| `DEPLOY_DRIVER.md` | `83dc47fbf652f6e6aba2eac2ff422037e21ecb9f0789cb987cb9f9858e38fb94` |

Reproduce the local controls only:

```powershell
python -B formal/atp-v24/reviews/deployment-driver/review_driver.py
```

The result reports hardening checks separately and never converts an accepted negative
fixture into a successful rejection. All reviewed input bytes must remain unchanged.
