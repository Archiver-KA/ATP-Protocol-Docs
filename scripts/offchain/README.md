# ATP metadata builder

[build_atp_metadata.py](build_atp_metadata.py) creates a deterministic metadata document for a
finalized Atom. It combines a pinned Core projection with finalization events, the configured
Vault and AssetRegistry, and the fee-claim status at the observation block. Optional RWA and
lineage statements remain in a separate publisher namespace.

The builder is read-only. It does not fetch a metadata URI, upload content, sign, publish to the
metadata registry, or send a transaction. Metadata publication and receipt claiming are optional
operations outside settlement.

## Requirements

- Python 3.10 or later; the script uses the standard library only.
- Foundry `cast` on `PATH`, or its executable path supplied with `--cast`. Ethereum Keccak and
  function selectors are calculated with `cast keccak` and `cast sig`; Python `hashlib.sha3_256`
  is not an interchangeable hash.
- An explicitly trusted AtomCore address and its Atom ID.
- The hash of the successful transaction that finalized the Atom, rather than a later receipt
  claim or fee-claim transaction.
- An exact observation block number at or after that transaction.
- An HTTP(S) JSON-RPC endpoint that retains the required historical state, blocks and transaction
  receipt, and supports EIP-1898 block-hash objects with `requireCanonical` for `eth_call` and
  `eth_getCode`. Unsupported or unavailable readbacks fail; the builder does not fall back to
  `latest`. RPC redirects are disabled.

The schema follows the current ATP v2.4 R-A interfaces: the unchanged 22-word `ReceiptData`,
the configured settlement modules, `feeClaimOf(bytes32,uint8)`, and the 34-word ACM `CaseSummary`
for award route `9`. Metadata `schemaVersion: 2` describes this JSON format; it is not the protocol
version. Version 2 adds the separately reconstructed `coreVerified.arbitrationAward` object;
it is `null` for other routes. An award requires matching Core finality, the configured case
manager's consumed record, and its `AwardDecisionConsumed` event. Filing or evidence alone
does not establish an award.

## Prepare publisher assertions

Save an optional local UTF-8 JSON file, for example `assertions.json`:

```json
{
  "rwaBinding": {
    "chainId": "8453",
    "tokenContract": "0x0000000000000000000000000000000000001234",
    "tokenId": "0",
    "lotRef": "0x1111111111111111111111111111111111111111111111111111111111111111"
  },
  "parentAtomKeys": [],
  "claims": {
    "label": "Example equipment lot",
    "issuer": "Example issuer, as stated by the publisher",
    "documentVersion": "1"
  }
}
```

These are illustrative values, not a verified RWA. Replace them with the publisher's intended
references. Use `"rwaBinding": null`, or omit that field, when making no RWA assertion. A present
binding requires all four fields: nonzero chain ID and contract address, a token ID that may be
zero, and a 32-byte lot reference that may be zero when no separate lot is asserted. The builder
does not call that contract or establish token ownership, issuer authority, asset existence or
legal rights.

`parentAtomKeys` contains up to 16 unique, nonzero canonical keys; an Atom cannot name its own
key as a parent. Compute each key from that parent's actual chain, Core and Atom:

```solidity
keccak256(abi.encode(uint256(chainId), address(atomCore), bytes32(atomId)))
```

This is standard fixed-width ABI encoding, not `abi.encodePacked`, string concatenation or a
hash of JSON. The registry's `atomKeyFor` helper computes the same value. Parent existence,
ancestry and ownership are publisher assertions; storing a parent key does not prove them.

Only `rwaBinding`, `parentAtomKeys` and `claims` are accepted at the top level of the assertion
file. Extra statements belong inside `claims`; they cannot replace `coreVerified`. Files larger
than 1 MiB, duplicate JSON keys and non-finite JSON constants are rejected. Do not place private
documents, credentials or confidential personal information in content intended for public
publication. A public URI or commitment does not provide access control.

## Run the builder

From the repository root, replace the uppercase placeholders with the approved source values:

```text
python scripts/offchain/build_atp_metadata.py --rpc-url RPC_URL --core CORE_ADDRESS --atom-id ATOM_ID --transaction-hash FINALIZATION_TX_HASH --block BLOCK_NUMBER --assertions assertions.json --output metadata/atom-revision-1.json
```

Quote arguments that contain spaces. `--assertions` is optional. `--publisher ROOT_ADDRESS`
selects the Buyer or Seller namespace; the default is the exact root Buyer read from Core.
Another address is rejected. This option describes the intended publisher, not proof that the
caller controls that root. Contract roots later publish through their own wallet calls.

The builder verifies that:

- every contract read uses the observation block hash with `requireCanonical`;
- Core, config registry, Vault, AssetRegistry and Engine backlinks agree;
- the successful finalization transaction is in the observed canonical chain, and its block
  timestamp agrees with Core's finalization timestamp;
- exactly one matching `AtomFinalized` comes from the trusted Core, and any `AssetSettled` comes
  from the configured AssetRegistry in that same transaction;
- event identities and payout amounts agree with Core, escrow and the asset lock;
- reconstructed disposition amounts conserve the lock and reproduce Core's committed decision
  hash, using both a local Ethereum hash and Core's hash helper;
- each fee claim agrees with the finalization obligation; and
- the observation and transaction block hashes have not changed during collection.

For award route `9`, the builder also verifies the ACM-to-Core backlink, the configured authority
profile, consumed source `ARBITRATION_AWARD` (`4`), exact decision/evidence/trace commitments,
and the same-transaction `AwardDecisionConsumed` emitter, authority, proof hash and relayer.
The committed committee must have three distinct nonzero members and threshold two. Its typed
hash is independently reconstructed from the ordered members. The fixed award eligibility time
must be `negotiationDeadline + 14 days`, and consumption must occur at or after it. Filing and
attestation are not prerequisites. Payouts must follow the 15% total-escrow fee with the approved
rounding rule; a fee rounded to zero has no claim.

The output records runtime code hashes as fingerprints. It does not compare them with an
independently approved release manifest or prove the code has been audited. All readback results
depend on the supplied Core and RPC being trusted; they are not independent consensus proofs.

## Read the resulting metadata

`coreVerified` contains the readback/event evidence, including the canonical Atom key, pinned
block, transaction and log references, `receiptData`, escrow amounts, disposition and fee claims.
Blockchain integers are represented as decimal strings to avoid loss of precision in JSON clients.

For an award, `arbitrationAward.caseSummary` contains the consumed case, policy/agreement,
authority profile, authority set, timing, decision/evidence/context and ordered-trace commitments.
`arbitrationAward.committee` records the authority address, members, threshold and commitment;
`authorityProofHash` commits to the proof accepted during execution. `finalizedBy` and the case's
`submitter` identify the relayer, who need not be a committee member or either root. The zero
`firstSigner`/`secondSigner` fields on an award do not imply missing authorization: those fields
are reserved for the two-root/Sinera consensus routes.

The builder does not fetch the raw proof or re-run ERC-1271 signature checks. It reports acceptance
by the configured authority during the successful settlement transaction. Revalidation at a later
block could differ for mutable contract wallets. It does not certify legal merits, physical asset
facts, or the offchain documents named by evidence hashes. The receipt's onchain `tokenURI` exposes
the route, relayer, award identifier (`resolutionId`), evidence hash and final case-trace commitment
without querying the ACM or authority; this builder joins the full provenance separately.

`publisherAssertions` contains the intended root publisher, RWA binding, parents and additional
claims. Its `UNPUBLISHED_REQUIRES_ROOT_PUBLICATION` label records that building a local file has
not authenticated its publisher. Later registry publication authenticates the root and content
digest; it does not certify arbitrary JSON fields named `coreVerified`. A consumer must verify
the bytes against the published digest and independently check the readback/evidence it relies
on. The JSON field name is not a trust certificate.

### Original quantity and final asset disposition

`coreVerified.receiptData.quantity` is the Atom's original transaction quantity. It is not the
Buyer's final entitlement and is not evidence of ownership of an external RWA token. Read the
four per-Atom buckets in `coreVerified.settlement.assetDisposition` for the actual internal
asset decision:

| Field | Recorded disposition |
|---|---|
| `entitledToBuyer` | Quantity credited to the Buyer's internal entitlement |
| `consumedForBuyer` | Quantity recorded as consumed for the Buyer |
| `unlockedToSeller` | Quantity returned to the Seller's available inventory |
| `burned` | Quantity removed through the configured burn disposition |

For a settled asset lock, those four amounts sum to the locked quantity. A pending cancellation
can retain a positive original quantity while all four buckets are zero: no inventory was ever
reserved, so there is no `AssetSettled` event to attribute. The builder checks the per-Atom lock;
it does not infer disposition from aggregate Buyer or Seller balances.

Monetary amounts use the settlement token's smallest unit. `companyFee`, `ecosystemFee` and
`heldDisputeFee` in the finalization event are fee obligations. They do not by themselves prove
that the fee recipient has received tokens. `feeClaimsAtPinnedBlock` distinguishes `ABSENT`,
`CLAIMABLE` and `PAID`; `CLAIMABLE` means an outstanding recorded claim, not a guarantee that
the token will currently permit its transfer. These statuses are observations at the pinned
block and can change after it.

## Exact-byte digest and sidecar

A successful run writes two new files:

```text
metadata/atom-revision-1.json
metadata/atom-revision-1.json.keccak256.json
```

The second file records `algorithm: "keccak256"`, `contentDigest`, `byteLength`, `schemaVersion`
and `atomKey`. The digest is computed over the exact bytes of the first file:

- UTF-8 without a byte-order mark;
- lexically sorted object keys and compact JSON separators;
- Unicode characters emitted without ASCII escaping; and
- exactly one final LF byte.

Hash the file's bytes, not a parsed/re-serialized object. Pretty-printing, changing newline
style, adding a BOM or normalizing Unicode changes the commitment. Use the stored exact bytes
for content hosting and check downloaded bytes against the sidecar. The builder does not fetch
or validate hosted content, and a correct digest does not ensure future availability.

Existing metadata or sidecar filenames are never overwritten. Use a new filename for each
revision. If a filesystem error interrupts writing the pair, inspect the local files and use
a fresh output name; a successful metadata write alone is not proof that the sidecar write
completed.

## Publish to the optional registry

Publishing is a separate transaction by the Atom's exact root Buyer or Seller. Use the approved
`ATPMetadataRegistry` whose immutable `atomCore()` matches the Core used by the builder. There
is no registry admin or delegated publisher that can substitute for a root, and each root has
its own `(atomKey, publisher)` revision history. The receipt's default publication reference
uses the Buyer namespace; the Seller cannot overwrite it.

After hosting the unchanged metadata bytes, construct the registry input:

| Registry input | Value |
|---|---|
| `atomId` | The original Atom ID, not its canonical key |
| `expectedPreviousRevision` | Current `latestRevision(atomKey, publisher)`; zero for the first publication |
| `input.metadataURI` | Location of the exact bytes; 1–2048 bytes |
| `input.contentDigest` | Sidecar `contentDigest` |
| `input.schemaVersion` | Sidecar `schemaVersion`, currently `2` |
| `input.rwaBinding` | The explicit RWA assertion; use the all-zero Solidity struct for JSON `null` |
| `input.parentAtomKeys` | The document's parent keys, in the same order |

The root submits:

```solidity
registry.publish(atomId, expectedPreviousRevision, input);
```

The expected revision prevents a stale submission from silently appending over another update.
The registry treats the URI as an opaque string; it does not validate its encoding, scheme or
availability. Use a valid UTF-8 URI appropriate for the intended offchain consumer.
Every successful publication is immutable and readable through `metadataAt`; a correction is
a new revision. The first nonzero RWA binding is permanent for that `(objectRef, publisher)`,
including across other Atoms with the same Core-derived object reference. Subsequent revisions
must repeat that binding; they cannot replace or clear it. An initially absent binding may be
set later. Metadata revisions do not replace Core's stable `objectRef` or asset identity.

The URI, RWA tuple and parent keys are distinct from the document digest. Registry publication
does not parse the hosted file to ensure its assertions match those separate fields. Consumers
must compare them. Receipt publication references identify the registry, publisher, revision
and digest so consumers can retrieve the corresponding immutable record; they do not turn its
RWA or lineage assertions into Core facts.

No builder action performs this transaction. A missing URI, unavailable metadata service or
failed publication does not prevent Atom settlement or optional receipt claiming.

## Offline checks

Run the independent Python fixture tests from the repository root:

```text
python -m unittest discover -s scripts/offchain -p test_build_atp_metadata.py -v
```

The tests use real `cast` hashes with a strict local RPC fixture. They do not contact a live
chain, send a transaction or compile Solidity. They cover emitter/source binding, event and
decision consistency, pending cancellation without a lock, fee-claim status, award emitter/proof,
committee and eligibility binding, award fee rounding, publisher separation, canonical bytes
and malformed input. They do not establish a live deployment's
identity or an external content service's availability.
