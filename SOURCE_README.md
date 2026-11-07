# ATP Protocol

ATP is the Sinera Commercial Atomic Execution Model implementation. The current
candidate uses protocol version `2.4.0` and EIP-712 domain version `2.4.0`.

The Solidity contracts cover atomic transaction lifecycles, intent validation,
asset reservation, escrow, settlement, delegated execution, arbitration, receipts,
and metadata commitments.

## Build and test

Requirements:

- Foundry (`forge` and `cast`).
- Solidity `0.8.24`, selected by `foundry.toml`.
- Python 3.10 or newer for the optional offchain metadata tools.

Dependency source is included under `lib/`: forge-std `1.14.0` and OpenZeppelin
Contracts `5.0.2`. No separate dependency installation is needed. Their license
notices are retained alongside the source.

```sh
git clone https://github.com/Archiver-KA/ATP-Protocol.git
cd ATP-Protocol
forge build --sizes --skip test --skip script
forge test
```

Additional local checks:

```sh
forge fmt --check
forge lint --severity high
python -m unittest discover -s scripts/offchain -p "test_*.py"
```

To use the stronger fuzz and invariant settings in PowerShell:

```powershell
$env:FOUNDRY_PROFILE = 'ci'
forge test
Remove-Item Env:FOUNDRY_PROFILE
```

The default profile runs 512 fuzz cases and 256 invariant runs at depth 128. The
`ci` profile uses 5,000 fuzz cases and 1,000 invariant runs at depth 500.

Seller delegation integration can be checked separately:

```sh
forge test --match-contract AtomCoreSellerDelegationTest -vv
```

This suite checks seller acceptance and revision through the real Core/module
stack, including session bounds, revocation, inventory and payment to the seller
Root. Seller spending counters are not sales quotas. These local EOA tests do
not demonstrate Privy gas sponsorship or real EIP-7702 execution.

## Repository map

| Path | Purpose |
|---|---|
| `src/core` | Atom lifecycle and intent validation |
| `src/config` | Append-only module configuration |
| `src/settlement` | Fee policy, custody and settlement coordination |
| `src/asset` | Inventory, reservation and terminal disposition accounting |
| `src/delegation` | Bounded root-created sessions and payer executors |
| `src/resolution` | Arbitration procedure and immutable 2-of-3 award authority |
| `src/automation` | Permissionless timeout adapter |
| `src/receipt` | Optional soulbound finality projection |
| `src/metadata` | Publisher commitments, RWA bindings and lineage |
| `src/token` | SIN token implementation |
| `src/interfaces`, `src/libraries`, `src/types` | Shared interfaces, helpers and types |
| `script` | Deployment implementation |
| `test` | Unit, integration, fuzz, invariant, soak and deployment tests |
| `scripts/offchain` | Metadata builder and Python tests |
| `lib` | Vendored Solidity dependencies and license notices |

`ResolutionManager.sol` and `IResolutionManager.sol` are retained as deprecated
compatibility and negative-test artifacts. The v2.4 registry rejects that module,
and the current deployment script does not use it.

## Offchain metadata

`scripts/offchain/build_atp_metadata.py` builds deterministic metadata from pinned,
read-only JSON-RPC evidence. It uses the Python standard library and Foundry
`cast`; it does not sign, publish or send transactions.

```sh
python scripts/offchain/build_atp_metadata.py --help
```

## Deployment

`script/DeployATP.s.sol` reads deployment settings from environment variables,
validates the chain and deployer, and creates a stack with creation paused.
Required configuration includes the dispute fee treasury and three distinct award
committee members. Consult the script for the complete set of environment inputs.

Do not commit private keys or `.env` files. A successful build or test run is not
production approval; deployment and release approval remain separate processes.

This repository contains implementation code and this README. Protocol documents,
audit reports, formal evidence, deployment records and generated artifacts are
maintained separately and excluded from version control here.
