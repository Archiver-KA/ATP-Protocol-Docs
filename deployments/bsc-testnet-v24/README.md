# ATP v2.4 / BSC testnet deployment

Status: **ATP v2.4 deployed and post-deployment checks passed; Core creation paused**.

See the [deployment result](DEPLOYMENT_RESULT_2026-09-20.md) for addresses, completed checks and remaining limits.

The [helper manifest](helper-manifest.json) records the three new chain-97 addresses.
Their [successful finalized receipts](driver-evidence/20260920T145542968764Z-broadcast-helpers.json)
and [complete runtime comparison](helper-runtime-check-20260920.json) bind them to the reviewed
wallet implementation and selected Seller owner. The [main deployment manifest](deployment-manifest.json)
records all 16 ATP module addresses at blocks 132156927 through 132157270.
The resolved [public inputs](public-inputs.json) use these wallets and the reviewed test token candidates.

All [45 main transactions](driver-evidence/20260920T151041333658Z-broadcast-protocol.json)
have successful finalized receipts; their bodies match the reviewed simulation, nonces 15 through 59.
The [constructor check](protocol-creation-check-20260920.json) matches complete initcode and arguments
for all 15 outer CREATEs. The factory-created SessionExecutor address and code are checked separately.
The [complete runtime check](protocol-runtime-check-20260920-retry1.json) matches all 19 contracts,
including compiler metadata and immutable values. The [state readback](protocol-state-check-20260920-batch1.json)
passed all 505 checks at one finalized block, including the active config, fee rates, immutable
2-of-3 committee, expected roles, empty initial custody and creation pause.

Main deployment gas cost was **0.0030932123 tBNB**, plus **0.0000953295 tBNB** for the three helpers.
Three distinct committee wallets share the supplied Seller owner: this test configuration has one
effective controller. The [21 diagnostic control checks](authority-control-20260920.json) passed:
one EIP-191 diagnostic signature, ERC-1271 acceptance/rejection and read-only owner execution,
with zero transactions submitted. The [role-history readback](protocol-role-history-20260920-publicnode.json)
passed 177 checks across 36 events and 17 role groups, using historical code absence and
exact final allowlists. The broadcaster retains no role in the six AccessControl modules.
Canary settlement, governance unpause and soak are not claimed by these readbacks.

The user authorized a new BSC testnet deployment after comprehensive verification. This directory
keeps the new candidate separate from `../bsc-testnet`, which records protocol `1.0.0` and a retired
`ResolutionManager` stack. No old addresses, balances, control claims or receipt evidence are
automatically reused. The user has subsequently identified a legacy test workspace for root-agent
key discovery; this helper neither reads it nor loads any secret file.

## Public configuration

Copy `public-inputs.example.json` to a new public configuration file and resolve every `null`.
The input names match the current `script/DeployATP.s.sol` exactly, excluding its private key.
The helper checks that interface directly and stops if the script's environment interface changes.

| Input group | Required decision / evidence |
|---|---|
| `EXPECTED_CHAIN_ID` | Fixed to string `97`; the RPC must independently return chain 97. |
| `EXPECTED_DEPLOYER` | Temporary broadcaster address; local signer must derive this address. |
| `ATP_ADMIN`, `ATP_GOVERNANCE`, `ATP_PAUSER`, `ATP_ISSUER`, `ATP_EMERGENCY` | Public addresses and evidence that their intended operators can perform the assigned actions. The five values need not all be distinct according to current code, but none may equal the broadcaster. |
| `SIN_INITIAL_HOLDER`, `SIN_INITIAL_SUPPLY` | Initial holder and positive supply in the smallest SIN units; SIN uses 18 decimals. |
| Company, ecosystem and dispute fee treasuries | Three mandatory nonzero public addresses. Code does not require them to be mutually distinct. Dispute and self-settlement fees are held as claims in the Vault for the configured dispute treasury. |
| `ATP_USDT`, `ATP_USDC` | Two distinct existing token contracts, their reviewed runtime hashes, decimals and behavior. Names are deployment aliases, not issuer authenticity evidence. Do not carry forward historical token addresses or a fixed six-decimal assumption without review. |
| Approval, execution and case authorities | Three distinct deployed contracts with nonempty runtime code. Review their ERC-1271/contract-call capabilities, controllers and upgrade policy; code presence alone does not prove operational capability. None may equal the broadcaster. |
| `ATP_AWARD_MEMBER_1/2/3` | Three distinct nonzero addresses, none the broadcaster. Members may be EOAs or ERC-1271 wallets; the committee threshold is fixed at 2. Current constructor rejects duplicate member addresses. Common ownership of three wallet contracts does not establish independent control. |
| `externalContracts` | Expected runtime Keccak-256 for both tokens and the three existing authority contracts, and reviewed token decimals. These are expectations from review, not values to copy blindly from whatever currently occupies an address. For proxies, runtime hash alone does not bind implementation/owners/threshold. |

Fee treasury and member identities may coincide if the deployment's chosen test arrangement needs
that; the three committee member addresses must still differ. Approval/execution/case authorities
also must differ from one another. The deployed committee is immutable and has no member rotation.

The [testnet authority support package](support/README.md) now prepares a minimal immutable
ECDSA-owner ERC-1271 wallet and owner-only execution, with twelve wallet tests and eight helper
deployment tests. The [combined twenty-test EVM run](support/runs/20260920T142710045882Z/result.json)
passed on 20 September. All three wallet instances are now deployed and verified as described above.
The [public identity plan](test-identity-plan.json) selects the supplied Seller address as owner
of three instances, which serve both the procedure authorities and the three committee seats.
Using three instances controlled by one key provides one effective controller, not independent
arbitrators. The production ATP contracts and deployment interface are unchanged.

`DEPLOYER_PRIVATE_KEY`, RPC URLs, API keys, passwords and mnemonics are deliberately absent from the
public template. Unknown fields are rejected. Never paste secrets into public JSON, reports or chat.

## Read-only helper

Requirements: Python 3.12 and `cast` on `PATH`. No third-party Python packages. All `cast` calls are
local encoders/hashes. Network access is limited by an explicit RPC-method allowlist to reads.
The tool never loads keys, mutates environment variables, signs, sends transactions or invokes Forge.
It suppresses raw RPC and subprocess errors because they can contain endpoint credentials.

Validate resolved configuration without RPC or `cast`:

```powershell
python deployments/bsc-testnet-v24/verify_deployment.py --inputs deployments/bsc-testnet-v24/public-inputs.json --offline --output deployments/bsc-testnet-v24/inputs-check-001.json
```

With `BSC_TESTNET_RPC_URL` already provided in the process environment, check the external contracts,
reviewed runtime hashes, token decimals, broadcaster balance and nonce:

```powershell
python deployments/bsc-testnet-v24/verify_deployment.py --inputs deployments/bsc-testnet-v24/public-inputs.json --output deployments/bsc-testnet-v24/preflight-001.json
```

The RPC must support the `finalized` block tag. The tool pins every state read to a finalized block
number, then rechecks that block's hash and the chain ID at completion. `--block N` is allowed only
when `N` is no later than the provider's finalized head. Provider honesty is an assumption; archive
capability may be needed for an old explicit block. Reports must be created at a new filename;
existing evidence is never overwritten. A partial RPC failure exits without a PASS report.

After deployment, fill `deployment-manifest.example.json` from the new broadcast artifact and
confirmed receipts, including the factory-created `SessionExecutor` implementation. Do not infer
addresses from the historical manifest. Run:

```powershell
python deployments/bsc-testnet-v24/verify_deployment.py --inputs deployments/bsc-testnet-v24/public-inputs.json --manifest deployments/bsc-testnet-v24/deployment-manifest.json --output deployments/bsc-testnet-v24/readback-001.json
```

Post-deployment checks cover all 16 code-bearing modules, the 13 `protocolVersion()` interfaces,
Core/Registry and module backlinks, active config and local config-ID recomputation, immutable
2-of-3 membership and local committee/profile hashing, fee constants/treasuries/token status, SIN
identity and initial distribution, creation pause, receipt soulbound flag, role-admin relationships,
known principal role grants/negatives and zero initial active Atom/escrow/fee-claim/asset-lock counts.
The snapshot should be taken before any canary moves initial SIN or creates Atoms.

`PASS_WITHIN_STATED_SCOPE` means only the checks described by `scope` passed. In particular,
post-deployment state readback **does not establish**:

- Full source-to-runtime linkage, immutable patching, constructor-input identity, verified sources,
  internal CREATE provenance, receipt completeness or broadcaster nonce continuity.
- Exhaustive AccessControl membership. The script checks every supplied role/treasury/member/token
  address and all module addresses; unknown holders require RoleGranted/RoleRevoked reconstruction.
- Signer availability, controller independence or the ability of contract authorities to issue the
  exact signatures and calls ATP requires. Proxy runtime hashes do not bind proxy implementations.
- Adequate gas budget, successful script simulation, formal proofs, full security review or canaries.

Run helper regression checks without RPC, signers or compilation:

```powershell
python -m unittest discover -s deployments/bsc-testnet-v24 -p "test_verify_deployment.py" -v
```

## Deployment procedure and remaining activation work

Steps 1 through 6 below are now recorded by the linked configuration, simulation, broadcast,
constructor, runtime, state and role-history evidence. Step 7 operator diagnostics also passed;
activation, canaries and step 8 soak remain future work.

1. Close the verification requirements applicable to this candidate; freeze sources, dependencies,
   Solidity/compiler settings, ABI, specifications and exact evidence hashes. Production promotion
   requirements remain distinct from this testnet validation deployment.
2. Resolve public configuration and signer/control arrangements. `DeployATP.run()` currently reads
   `DEPLOYER_PRIVATE_KEY` from process environment; `forge --account` alone cannot satisfy that code.
   A keystore-only broadcaster needs an explicitly reviewed alternative runner. Do not blindly run
   the historical wrapper: it loads a hard-coded legacy `.env`, sets retired `ATP_RESOLVER`, and omits
   the new fee/profile/committee inputs.
3. Review external token and authority implementations, state and control. Verify supported BSC
   execution rules against the frozen compiler target. Simulate the exact current deployment script
   on chain 97, record gas/nonce and check funding with a concrete margin. Do not broadcast from this
   read-only helper. Preserve an exact public-input hash without private key material.
4. Broadcast the new stack only after those checks. Deployment is multi-transaction: if a receipt
   fails, inspect the actual nonce/receipts and completed handoff before resuming; never assume global
   rollback or blindly restart at nonce zero. `AtomCore` is deliberately creation-paused before config
   activation and remains paused after role handoff.
5. Archive all new receipts and transactions, chain ID, nonce range, block hashes, CREATE targets and
   runtime code. Match every constructor input and creation bytecode to the frozen build, including
   factory-created implementation code. Reproduce compiler output and patch immutable references
   using the actual constructor inputs before comparing deployed runtime.
6. Execute the read-only state checks above. Independently reconstruct all role grants/revocations
   from each creation block through the pinned readback block and require exact final allowlists.
   Confirm no temporary deployer seat, unexpected holder, intervening config or role mutation. For
   any contract-based admin/member/authority, inspect its own implementation and control state.
7. Verify operator control, then use governance to unpause when ready for authorized canaries.
   Exercise normal/pending exits, self-settlement and award routes, deadline boundaries, invalid
   signatures, fee claims, config draining, delegation and optional receipt/metadata behavior.
   Public BSC testnet timestamps cannot be warped; the fixed final award waiting period still applies.
   Local time-warp tests do not replace a real delayed testnet award canary.
8. Archive reconciled principal/fee/assets, monitored soak and final addresses with evidence linked
   to the frozen source. Update release-gate dispositions using actual results; this preparation is
   not a completed whole-protocol audit/formal claim.

## Role-event readback

The new `verify_role_history.py` prepares that role-history check for the six ATP
AccessControl modules. It queries all grant, revoke and admin-change events from the
manifest's first deployment block to a finalized readback block; requires absence of
code before that interval; reconstructs every observed role; compares final members
and role admins against the deployment allowlist; cross-checks event receipts,
canonical block hashes and current membership, including former holders and the
broadcaster. Unknown role hashes fail the allowlist check.

Its [25 local adversarial tests pass](role-history-tooling/20260918T082027973773Z/result.json).
A separate bounded review added block/transaction
ordering and receipt-identity checks, pinned the local ABI encoder before/after, and
required the Core to remain paused at readback. Its first live historical-code read was
unavailable because the RPC returned `missing trie node` for the predeployment block.
The failed attempt is preserved. A second public provider then served historical state and logs:
the [actual archival run](protocol-role-history-20260920-publicnode.json) passed all 177 checks,
including six predeployment code-absence checks, 36 events, exact membership of 17 role groups
and no remaining broadcaster role. Its [transport record](role-readback-transport-20260920.json)
identifies the public endpoint and application User-Agent; no credential file was read for that run.

An optional canonical-CREATE freshness mode was also implemented and tested, but the successful
live report uses the original historical code-absence mode. The failed CREATE-mode RPC attempt
was not converted into a PASS. Provider log completeness remains an assumption; exact source/runtime
provenance is recorded separately. External wallet ownership and external token roles are outside
this role-history tool's scope.

```powershell
python deployments/bsc-testnet-v24/verify_role_history.py --inputs deployments/bsc-testnet-v24/public-inputs.json --manifest deployments/bsc-testnet-v24/deployment-manifest.json --output deployments/bsc-testnet-v24/role-history-001.json
```

## Source anchors

- `script/DeployATP.s.sol`: `run`, `_validateInputs`, `_deploy`, `_assertDeployment`,
  `_assertAwardCommittee`, `_assertFinalAuthorities` and `_assertModuleVersions`.
- `src/libraries/ATPHashing.sol`: authority-profile and config-ID encodings.
- `src/resolution/ArbitrationAwardAuthority.sol`: immutable members/threshold/committee hash.
- `src/settlement/SettlementFeePolicy.sol`: 150/250 normal and 500/1500 dispute fee basis points.
- `src/types/ATPTypes.sol`: `ConfigStatus.ACTIVE == 1`.
- `docs/ATP_RELEASE_SECURITY_GATES.md`: release evidence requirements and limitations.
