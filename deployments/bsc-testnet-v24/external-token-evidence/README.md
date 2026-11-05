# Existing BSC testnet token candidates

These are historical faucet mocks, not production stablecoins or a newly deployed
ATP stack. No signature, faucet claim, token approval or transaction was submitted
by these checks.

The [initial finalized-block comparison](20260918T070047355686Z/result.json)
retains status **UNRESOLVED_MATCH**: both token runtimes have 2,892 bytes and match
the reviewed artifact's executable bytes after its declared decimals immutable is
set to the observed value 6. The 53-byte CBOR trailers differ. The
[diagnostic](20260918T070047355686Z/metadata-difference-diagnostic.json) records
both trailers and the first differing byte; it does not relabel the full comparison
as an exact match. Public IPFS retrieval attempts did not obtain the missing
metadata.

The [subsequent creation check](creation-20260918T080334499655Z/result.json)
matched both complete CREATE transaction inputs to the archived chain-97
deployment records, checked successful live receipts and contract addresses,
confirmed their creation-block hashes, and rechecked that current runtime bytes
remain identical to the initial comparison. Selected public transactions,
receipts and archive records are retained with SHA-256 hashes. Constructor
argument labels still come from that archive; no independent ABI decoding or
legacy compiler replay is claimed here.

| Candidate | Address |
| --- | --- |
| USDT test mock | `0x8800279B4a5528628ef069698169C58B89377809` |
| USDC test mock | `0xbdcA834A71F5BFF1420eb5D1B0491d58a33141E5` |

The source is ordinary ERC-20 with access-controlled minting and fixed decimals.
The runtime comparison is conditional on the archived compiler artifact and its
source bindings. Complete role history, current operator control, exact metadata
provenance and a fresh compiler reproduction are separate facts not established
by these two checks. Testnet inclusion has not yet been selected in a resolved
public deployment configuration.
