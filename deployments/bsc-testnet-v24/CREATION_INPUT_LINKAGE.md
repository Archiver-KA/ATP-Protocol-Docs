# Offline CREATE input linkage

`check_creation_inputs.py` compares the public deployment driver's transaction rows to the same hash-bound compiler artifact bundle used by `verify_runtime_linkage.py`. It reads public reports, compiler artifacts and reviewed sources; its only subprocess is the pinned, environment-scrubbed local Keccak encoder. It has no compiler, RPC, signing, secret-loading or broadcast operation.

For each outer CREATE it checks the complete compiler creation bytecode, including metadata, followed by the exact constructor ABI arguments. The artifact ABI must match the reviewed static signature. There are no wildcard bytes, stripped metadata, trailing arguments or unresolved library links. Compiler input contents, output, ABI, compiler settings and artifact hashes are checked through the runtime verifier's source-binding loader. Deployment scripts are also explicitly pinned; a script change requires reviewing the constructor mapping.

The helper lane requires three `BscTestnetAuthorityWallet` creations in approval/execution/case order, with an explicit owner distinct from the explicit broadcaster. The protocol lane follows all fifteen outer creations in `DeployATP._deploy`. Every supplied transaction consumes a consecutive broadcaster nonce, including calls between creations. The checker derives each CREATE address from RLP(sender, nonce) and Keccak; each reported address must match. Protocol constructor dependencies use these derived addresses and the reviewed public inputs.

`SessionExecutor` is not an outer transaction. Its predicted address is CREATE(factory, nonce 1), as specified by the pinned factory constructor. The checker loads its bound artifact/empty constructor ABI and may compare the predicted address to a completed deployment manifest. This is **address-formula evidence only**, not an internal execution trace. Complete runtime linkage is a separate check.

From the workspace root, helper example:

```powershell
python -B deployments/bsc-testnet-v24/check_creation_inputs.py --report deployments/bsc-testnet-v24/driver-evidence/20260920T145542968764Z-broadcast-helpers.json --artifacts deployments/bsc-testnet-v24/runtime-artifact-bundle.json --broadcaster 0x181900c2a330207f8f2b1659d08bb589a474a17f --owner 0x282be18838d7079c215f49749a9606d77e00888b --output deployments/bsc-testnet-v24/helper-creation-input-check-20260920.json
```

Protocol mode uses `--inputs deployments/bsc-testnet-v24/public-inputs.json` in place of `--owner`, and a bundle containing all sixteen module artifacts. An optional `--manifest <completed-manifest.json>` adds exact address equality for all sixteen modules. A simulation does not need fabricated deployment block numbers or a provisional config ID. Use a fresh output filename for every invocation; existing evidence is never overwritten.

Output is initialized as `FAILED` before parsing/checking and becomes `OFFLINE_COMPLETE_CREATE_INPUTS_PASS` only after every check and source/artifact/tool before/after binding succeeds. This status does **not** authenticate the supplied report against the chain, validate non-creation CALL calldata, prove execution/finality, or establish runtime equivalence. Those remain separate driver/readback/runtime gates. The checker accepts successful simulation reports and completed public broadcast reports, without silently elevating either to independent chain evidence.

`python -B deployments/bsc-testnet-v24/test_check_creation_inputs.py` runs eleven local controls: RLP boundaries and actual public helper address vectors; constructor argument/type/width checks for all modules; interspersed protocol CALL nonces; changed nonce/address/sender/owner/chain/order rejection; manifest/internal-address mismatch; complete opcode, metadata, constructor, truncation and trailing-byte rejection; artifact/build hash rejection. A read-only regression loads the original completed helper simulation's nineteen compiler sources. No tests run an EVM, compiler, live RPC, signer or broadcaster.
