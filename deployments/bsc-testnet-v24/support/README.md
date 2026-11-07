# BSC testnet authority wallet — NOT_FOR_PRODUCTION

Status: **LOCAL_20_TESTS_VERIFIED**, 20 September 2026; no live deployment is established here.

The [completed offline run](runs/20260920T142710045882Z/result.json) passed the exact
12 wallet tests and eight deployment-script guard/return tests. Its result SHA-256 is
ca652a0cf77186fb5a8054ece812a23962d65b354a0bac1740c508ce1b359b06.
The [evidence review](../../../formal/atp-v24/reviews/support-concrete-20260920/REVIEW.md)
verified raw outcomes, all bindings/archives and four compiler artifacts without rerunning tests.

`BscTestnetAuthorityWallet.sol` is a minimal, nonupgradeable ERC-1271 authority wallet for local
testing and BSC testnet deployment preparation. Its constructor rejects every chain ID except
97 and requires a nonzero owner with no runtime code at construction. The immutable owner is
validated as an ECDSA key address using the repository's pinned OpenZeppelin `ECDSA.tryRecover`.
There is no proxy, owner rotation, upgrade function, module system or delegatecall.

The selected public owner is Seller 0x282Be18838D7079C215F49749a9606d77e00888b;
the separate broadcaster is 0x181900C2a330207f8F2b1659D08bb589a474A17F. See
[deployment-script inputs](DEPLOYMENT_SCRIPT.md) for the full interface and role mapping.
The recorded local test run used disposable fixtures, without real-key loading, RPC or broadcast.
The production `DeployATP` and existing `src/` and `test/` files are unchanged by this support work.
Actual deployed addresses, runtime immutable linkage and owner control require deployment evidence.

## Authority roles and control

Three distinct instances can provide the contract addresses required for:

| ATP role | Wallet capability used |
|---|---|
| Sinera approval authority | `isValidSignature` validates the owner's signature over the ACM digest |
| Sinera execution authority | Owner calls `execute` to call the Core; the Core observes this wallet as caller |
| Case authority | Owner calls `execute` to submit the ACM attestation; the ACM observes this wallet as caller |

**Three instances with one owner give one effective controller.** Distinct contract addresses do
not provide independent human approvals or a multisig. The selected temporary testnet arrangement
uses these same three addresses as the committee's three distinct seats. This script does not
configure ATP itself; the subsequent protocol deployment consumes those returned addresses.

The constructor's code-length check rejects an already deployed contract owner. It cannot prove
control of the supplied private key, exclude an address under construction, or prevent a future
change to that address's code. Before any testnet use, the chosen owner must be independently
confirmed as the intended accessible ECDSA key address. Lost ownership cannot be rotated in this
helper. This limited testnet design is **NOT_FOR_PRODUCTION**.

## Interfaces

`isValidSignature(bytes32 digest, bytes signature)` returns the standard ERC-1271 magic value
only when pinned OpenZeppelin recovery succeeds and yields the immutable owner. The current
`bytes` overload accepts 65-byte `r || s || v` signatures, enforces low `s` and valid recovery,
and rejects malformed encodings, high `s`, invalid `v` and other signers with `0xffffffff`.

The wallet uses the supplied digest directly: sign the exact ATP/ACM EIP-712 digest, without adding
a second personal-message prefix. It does not independently reconstruct ATP typed data or enforce
caller/domain/expiry policy; the consuming protocol supplies that digest and checks its context.
ERC-1271 validation is public and does not itself execute a transaction.

`execute(address target, uint256 value, bytes data)` is payable and owner-only. It uses ordinary
`CALL`, spending the explicit value from the wallet's available native balance, including any
value attached to this call. It preserves return data and bubbles target revert data byte for
byte, including an empty revert. There is no signature-based execution relay.

The target must be nonzero. Nonempty calldata requires code at the target, preventing an
accidental function call to an EOA from silently succeeding. Empty calldata also allows native
transfers to an EOA. A payable `receive` supports plain funding; the owner can recover native
funds with `execute(owner, amount, bytes(""))`, including funds already present in the wallet.
An ERC-20 balance can be transferred by executing the token's transfer function. No treasury,
protocol escrow or fee recipient is assigned by these files.

## Completed local tests and remaining evidence

The companion `BscTestnetAuthorityWallet.t.sol` lives in this support folder, outside the existing
test tree. Its twelve tests cover:

- Valid owner signatures through both the wallet and the actual OpenZeppelin ERC-1271 consumer.
- Wrong signer, changed digest, empty/64-byte signatures, invalid `v`, and malleated high `s`.
- Unauthorized execution leaving the target unchanged.
- Owner execution preserving the wallet's caller identity, return data, and explicit native value.
- Exact custom-error and empty revert propagation.
- Rejection of a non-contract target with calldata and of the zero target.
- Plain native funding, failed unauthorized recovery and successful owner recovery to an EOA.
- Funding an explicit execution with value attached to that call.
- Zero/deployed-contract owner rejection and chain-ID 1/56 rejection with a positive chain-97 case.

The keys in the test file are public, disposable fixtures. They do not identify the selected wallet
owner or come from a real keystore. The completed run's `vm.sign` and `vm.chainId` operations were
local test operations, not real-wallet signing or testnet deployment. The additional eight script
tests exercised the internal guard/creation path without invoking its environment/broadcast `run()`.

`preparation.json` and the preparation manifests remain historical records; their `NOT_RUN`
labels describe preparation time. The completed run contains frozen source/config/tool manifests,
raw results and all compiler outputs. Wallet runtime template size is 1,200 bytes, compiled with
solc 0.8.24, optimizer 500, viaIR and Cancun. The complete bytecode matches archived build-info;
this is not yet source-to-deployed-runtime evidence. Live transaction simulation, gas sufficiency,
constructor/immutable linkage, real owner control and deployment receipts remain separate checks.
No formal-security or production-readiness claim is made. This documentation was updated after
the run; frozen evidence and old manifests were not rebound or overwritten.
