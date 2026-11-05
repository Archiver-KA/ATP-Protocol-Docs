# Three authority wallets for the authorized BSC testnet configuration

Status: **PREPARED_NOT_COMPILED_TESTED_SIMULATED_OR_BROADCAST**, 20 September 2026.
This is testnet support only: **NOT_FOR_PRODUCTION**. The existing wallet and its
twelve-test source files remain unchanged. The older README/preparation records
describe the initial 18 September preparation; this document records the later
explicit public configuration selected by the coordinator.

## Interface and selected public inputs

Contract: DeployBscTestnetAuthorityWallets in DeployBscTestnetAuthorityWallets.s.sol.
Entry point: run(), returning AuthorityWallets with exactly these three fields:

- sineraApprovalAuthority
- sineraExecutionAuthority
- caseAuthority

The script follows the existing DeployATP environment convention. Required
variables, read only when the script is actually executed:

| Variable | Value or meaning |
|---|---|
| EXPECTED_CHAIN_ID | 97; every other configured chain ID is rejected |
| EXPECTED_DEPLOYER | 0x181900C2a330207f8F2b1659D08bb589a474A17F |
| ATP_TESTNET_AUTHORITY_OWNER | 0x282Be18838D7079C215F49749a9606d77e00888b, the selected Seller |
| DEPLOYER_PRIVATE_KEY | Broadcaster key, supplied only in the later protected execution environment; never an ABI or CLI argument |

The script does not hardcode the selected addresses: they must be supplied
explicitly and preserved in the execution record. Buyer
0xB43F3f31fae56C4e8C0be36EC6f84dD5B1571c14 is not an input to this wallet deployment.

The script checks both expected and actual chain IDs against 97, checks that
owner is nonzero and has no code, and rejects owner equal to broadcaster.
Public checks happen before reading the private-key variable. It derives the
actual broadcaster with vm.addr(key) and requires equality with EXPECTED_DEPLOYER
before vm.startBroadcast(key). There is no default owner, implicit sender,
console key output, key-file reader, Python secret loader or private key embedded
in these sources. Preparation did not read any real key or invoke run().

## Deployment and role mapping

The creation path makes exactly three ordinary CREATE deployments of the existing
reviewed BscTestnetAuthorityWallet, all with the same explicit immutable owner.
It checks that returned addresses are distinct, have code, report the expected
owner and retain the chain-97 constant. It transfers no native value and creates
no factory, proxy, token or ATP module.

Use the three successful deployed addresses as follows:

| Returned field | DeployATP parameter | Award seat |
|---|---|---|
| sineraApprovalAuthority | sineraApprovalAuthority / ATP_SINERA_APPROVAL_AUTHORITY | awardMember1 / ATP_AWARD_MEMBER_1 |
| sineraExecutionAuthority | sineraExecutionAuthority / ATP_SINERA_EXECUTION_AUTHORITY | awardMember2 / ATP_AWARD_MEMBER_2 |
| caseAuthority | caseAuthority / ATP_CASE_AUTHORITY | awardMember3 / ATP_AWARD_MEMBER_3 |

**Three contracts with one owner give one effective controller.** The owner can
produce signatures valid at all three ERC-1271 wallets, so a two-of-three
committee made from these addresses does not provide independent arbitrators.
This is the explicitly selected temporary testnet arrangement.

Fee recipients and admin/governance/pauser/issuer/emergency remain separate
DeployATP inputs selected as Seller by the coordinator. This wallet script
does not configure those roles or move protocol funds. Root src/ and script/
are unchanged.

Forge broadcasts the three creates as separate transactions, not an atomic
on-chain batch. After interruption, reconcile each receipt/address/code/owner
against the broadcast artifact before proceeding; a completed prefix remains
deployed. Do not infer all three deployments from a successful earlier receipt.
Returned simulation addresses alone are not deployed-code evidence.

## Prepared local tests and execution boundary

DeployBscTestnetAuthorityWallets.t.sol adds a separate eight-test suite covering:

- Matching public execution context.
- Rejection of configured chain IDs other than 97 and actual chains 1/56.
- Zero or mismatched broadcaster.
- Zero/deployed-contract owner and owner equal to broadcaster.
- Exactly three successful creates, distinct returned contract addresses and
  correct immutable owners.
- Broadcaster cannot execute through any returned wallet; owner can, and each
  target sees that specific wallet as caller.

The test adapter exposes the exact internal validation and creation/readback
path; no production wallet logic is copied. It uses fixture addresses only,
without environment reads, private keys, vm.sign, run() or startBroadcast().
Thus these tests do not establish the future secret-loader environment,
transaction signing, real RPC simulation or successful broadcast.

The default run_wallet_tests.py selection remains wallet12. Its explicit
--include-deployment-script mode stages all four support sources and requires
exactly two suites and 20 individually successful tests in one isolated build.
It captures the wallet, script and both test artifacts with their compiler/input
bindings. See RUNNER.md for the scheduled command; this mode does not invoke
the script's run() entry point. The coordinator must retain the actual 20-test
outcomes before script use. No Solidity compile/test/simulation, network call,
signing or broadcast was performed in this preparation.
