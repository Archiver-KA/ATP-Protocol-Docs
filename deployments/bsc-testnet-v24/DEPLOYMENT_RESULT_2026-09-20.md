# ATP v2.4 deployment result — 20 September 2026

The fresh BSC testnet deployment is complete. All 45 main transactions succeeded and
their receipts were checked against canonical finalized chain-97 blocks. Core creation
is paused. The stack is ready for the remaining activation and canary work, subject to
the limitations below; this is not a production release or a whole-protocol proof.

## Addresses and configuration

The [deployment manifest](deployment-manifest.json) contains all 16 ATP modules.
The [evidence index](deployment-evidence-index-20260920.json) binds the twelve primary
deployment/readback files by SHA-256 and lists the remaining work explicitly.

| Contract | Address |
|---|---|
| AtomCore | `0xffa709eb291b881e1e24495aa1d1db5d51064737` |
| EscrowVault | `0x0c8a863528c96d62831f807a0cc7154b16d612e1` |
| ArbitrationCaseManager | `0xe206a15ed20d491d3f70b22433170bd0fd9febad` |
| ArbitrationAwardAuthority | `0x4ad1087ea48a47ef5e9e0a552c31070d900714a1` |
| ATPReceipt | `0x96c419afcd4317009b838189e5bbb6de91d6d1ed` |
| ATPMetadataRegistry | `0xb0f9f16d1759dab2ecb101f7187b4f78a760a63c` |

The active config ID is
`0x5d1738cc79859b6c854d9b3d2a6edd368393b4b3c323cf879bd55689ad802e07`.
Main deployment nonces are 15 through 59, at blocks 132156927 through 132157270.
The three helper wallets used nonces 12 through 14. Actual gas cost was
**0.0031885418 tBNB** total: 0.0030932123 for ATP and 0.0000953295 for the helpers.

The [public inputs](public-inputs.json) select Seller
`0x282be18838d7079c215f49749a9606d77e00888b` for the human roles, fee treasuries,
initial SIN holder and owner of the three distinct authority wallets. The broadcaster
is `0x181900c2a330207f8f2b1659d08bb589a474a17f`. SIN initial supply is 1,000,000.
The helper addresses and their ownership are recorded in the [helper manifest](helper-manifest.json).

The deployed source implements R-A: negotiation followed by arbitration; independent
2-of-3 award execution starts at `Tn + 14 days`; self-settlement uses a 5% fee and
independent awards use 15%. Fixed-recipient fee claims remain separate in the Vault.
Metadata resolution remains outside settlement. The deployment does not shorten or
bypass the final award waiting period.

## Completed checks

| Evidence | Result and scope |
|---|---|
| [Broadcast and finalized receipts](driver-evidence/20260920T151041333658Z-broadcast-protocol.json) | 45 successful receipts; exact reviewed transaction bodies, sender, nonces, canonical blocks and finality checked by the driver. |
| [Independent published-receipt review](../../formal/atp-v24/reviews/protocol-deployment-receipts/REVIEW.md) | Offline cross-check of the 45 bodies, manifest, address derivation, config and costs; does not independently query chain finality. |
| [Constructor inputs](protocol-creation-check-20260920.json) | Complete bytecode and constructor arguments for all 15 outer CREATEs match the retained build. The factory implementation address is derived separately; this report is not an internal execution trace. |
| [Runtime linkage](protocol-runtime-check-20260920-retry1.json) | All 19 complete runtimes match compiler artifacts with explicit immutable values, including CBOR metadata. No metadata stripping or wildcard slots. |
| [State readback](protocol-state-check-20260920-batch1.json) | 505 checks passed at one finalized block: versions, links, active config, fee constants, 2-of-3 committee, expected roles, initial SIN distribution, empty custody counters and Core creation pause. |
| [Role-event history](protocol-role-history-20260920-publicnode.json) | 177 checks passed across 36 events and 17 role groups in six modules. Historical predeployment code was absent; final memberships exactly match allowlists and the broadcaster holds no role. |
| [Diagnostic authority control](authority-control-20260920.json) | 21 checks passed using a public EIP-191 diagnostic signature and read-only calls. Duplicate seats and trailing proof bytes are rejected. No transaction, ATP intent or award was signed by this check. |

The first provider did not serve historical state (`missing trie node`) and rejected
log ranges (`limit exceeded`). A second public provider supplied both historical state
and logs; the ordinary historical code-absence mode then passed. The [transport record](role-readback-transport-20260920.json)
documents that run. The optional CREATE-freshness mode was tested separately but was not
used for the successful live result. Earlier failures remain preserved and are not PASS results.
An [independent offline replay](../../formal/atp-v24/reviews/protocol-role-freshness/actual-archival-review/runs/20260920T154805033868Z/result.json)
also matched 260 checks against the retained archival evidence, including reconstructed
memberships and broadcaster removal; it did not independently query the provider.

## Verification-tool corrections

The first post-deployment checks stopped because the runtime verifier omitted SIN's
inherited EIP712 immutables, Windows rejected an oversized bytecode command argument,
and the RPC no longer served a pinned state after a long sequential read.
The fixes add the explicit SIN `Sinera / 1` domain, pass the complete hash input on stdin,
and optionally batch independent calls at the same pinned block. They do not change
production Solidity, constructor inputs or deployed code.

The [diagnostic record](post-deploy-readback-diagnostics-20260920.json) preserves the failures.
The [runtime-map review](../../formal/atp-v24/reviews/runtime-sin-immutables/REVIEW.md)
and [state transport review](../../formal/atp-v24/reviews/state-batch-readback/REVIEW.md)
record the corrections and their bounded local checks. The [independent readback review](../../formal/atp-v24/reviews/post-deployment-readback/REVIEW.md)
recomputed all 19 expected runtimes, checked the recorded state values and recovered the
public diagnostic signature offline; it did not independently replay the RPC calls. Historical report/tool hashes
remain separate from the corrected tools.

## Remaining limits

- Core creation remains paused. No live settlement canary, delayed award canary or
  monitored soak has been completed for this new stack.
- The three authority wallets share one owner. The code enforces two distinct seats,
  but this temporary test arrangement has one effective controller.
- The existing source tests and scoped formal results are retained in the
  [audit index](../../audit/v24-comprehensive-2026-09-18/README.md). Full-domain Vault
  obligations and the symbolic award counterexample remain incomplete or unresolved;
  finite concrete successes do not replace universal proofs.
- The two selected stablecoin addresses are test mocks. Their historical full-runtime
  metadata mismatch remains disclosed in the external-token evidence.
- Final arbitration still depends on the intended quorum. A hostile mandatory payout
  token can also prevent transfer; the checks do not establish an unconditional exit
  for arbitrary tokens or absence of every exploitable vulnerability.
- RPC receipts, logs and state rely on provider correctness and completeness. These
  local and separate-agent reviews are not certification by an external audit firm.
