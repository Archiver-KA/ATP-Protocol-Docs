# ATP Documentation Authority

## Current document scope and authority

The [ATP 2.5.0 seller-paid SIN fee candidate](ATP_V25_STABLECOIN_SIN_FEE_CANDIDATE.md)
provides the integration summary. The normative specification below defines the
2.5.0 implementation candidate. Existing 2.4.0 deployments retain their original
settlement rules and evidence cutoffs.

Complete document-family routing: the numbered v1.0.0 architecture/security documents, their native/DOCX copies, and all dated formal, audit and deployment reports retain their original versions and evidence cutoffs. They are historical references, not competing ATP 2.4 specifications. The synchronization register identifies every reviewed document by Drive ID.

All versioned website content-spec, page-copy, legal-copy, QA and replacement-manifest artifacts in SINERA and SINERA-DOC are retained design/publication candidates. The seven implemented public routes remain /, /protocol, /tokenomics, /roadmap, /blog, /about and /whitepaper. Existing baseline and legal publication decisions remain OPEN; no historical candidate gains acceptance through this index.

All SNR migration drafts remain subject to exact deployed-interface binding and their existing blockers. Current state and dispute interpretation follows ATP 2.4, while pinned historical interfaces are not relabeled. The IP master set remains tied to its ATP 2.1 reference embodiment; RTB-001 is OPEN and P6 filing-ready is NO. Skill suite pins remain unchanged and ATP 2.4 compatibility is NOT_VERIFIED.

[ATP normative specification](https://drive.google.com/file/d/1nN4Mba8Jqih0N2NAAmySPLx8lGLzQL9T/view) | [Release and security gates](https://drive.google.com/file/d/10iz0-99qz2PxVh8aXU4nDlLsRvrv1CmN/view) | [Documentation authority index](https://drive.google.com/file/d/1Utx3RtNyJUQ76PsLU3WifKy169Jgg8t-/view)


## Cross-corpus routing reconciliation — 27 September 2026

This index routes evidence; it does not promote a deployment or rewrite frozen history.
The revision metadata below describes the retained 18 September baseline.

| Material | Current disposition |
|---|---|
| [ATP specification](https://drive.google.com/file/d/1nN4Mba8Jqih0N2NAAmySPLx8lGLzQL9T/view) | Sole normative protocol and EIP-712 `2.4.0` source. |
| [Release/security gates](https://drive.google.com/file/d/10iz0-99qz2PxVh8aXU4nDlLsRvrv1CmN/view) | Sole live release verdict and current evidence disposition; reconciles the 20 September testnet record. |
| [Later audit index](https://drive.google.com/file/d/1y6XpPUuqTz0qeseyMLCbchQ3s5b_ZcuN/view) and [deployment/readback](https://drive.google.com/file/d/1s4nwtgjsoOi6fmiJ_y8RJbpN9XuNeUNI/view) | Dated evidence, not independent release authorities. |
| Core Architecture / Lightpaper / public protocol and whitepaper baseline 1.0 | Historical or derived explanatory material. Baseline 1.0, EIP-712 `1` and ResolutionManager passages are not current ATP 2.4 integration instructions. Preserve frozen originals; use this routing notice and the normative source for current work. |
| Business V1 / Vietnamese worktree and English translations | Business source hierarchy remains in force. Fee statements need route-specific scope; D1/Designed is not implementation evidence. |
| Skill suite 0.6.0, atomizer 0.4 and legacy atomizer 0.2 | Existing pins remain. ATP 2.4 runtime compatibility is NOT_VERIFIED; no version relabel substitutes for conformance evidence. |

A source/specification mismatch blocks acceptance; implementation behavior cannot silently override normative semantics.

See the [cross-corpus synchronization register](https://drive.google.com/file/d/1KBXb9zJfg8ExPsjm3N5eo7R3njBxw13p/view) for corrected reading copies, retained exports, and remaining evidence work. This register does not own protocol semantics or release verdicts.



**Protocol line:** ATP `2.5.0` candidate\
**Status:** canonical documentation index  
**Last normalized:** 20 August 2026  
**Retained baseline revision:** 18 September 2026 (ATP `2.4.0`, approved R-A independent-award candidate; dated checks recorded in the release gates)

This file defines which document owns each kind of statement. It exists to prevent two documents
from acting as competing sources of truth.

## Authority by domain

| Domain | Authoritative document | Role |
|---|---|---|
| Protocol requirements, schemas, actors, invariants and permitted transitions | [`ATP_PROTOCOL_SPECIFICATION.md`](ATP_PROTOCOL_SPECIFICATION.md) | **Normative** |
| Exact implementation paths, callers and time-boundary map | [`ATP_PROTOCOL_STAGE_MACHINE.md`](ATP_PROTOCOL_STAGE_MACHINE.md) | Derived, source-linked review map |
| Security assumptions, threats and residual risk | [`THREAT_MODEL.md`](THREAT_MODEL.md) | Security analysis; cannot redefine protocol semantics |
| Requirement-to-source/test/evidence traceability | [`CONFORMANCE_MATRIX.md`](CONFORMANCE_MATRIX.md) | Derived evidence map |
| Release status, migration disposition and security/formal/deployment gates | [`ATP_RELEASE_SECURITY_GATES.md`](ATP_RELEASE_SECURITY_GATES.md) | **Authoritative release gate** |
| Wallet, funding, vendor and automation integration guidance | [`ATP_WALLET_FUNDING_DELEGATION_GUIDE.md`](ATP_WALLET_FUNDING_DELEGATION_GUIDE.md) | Explicitly non-normative integration guide |
| Repository entry point and commands | [`../README.md`](../README.md) | Navigation only |

The Solidity under `src/` is the executable implementation candidate. A mismatch between source
and the normative protocol specification is a release blocker; neither silently overrides the
other. The Stage Machine and Conformance Matrix must be regenerated or corrected after every
semantic source change.

## Precedence and conflict handling

1. Only `ATP_PROTOCOL_SPECIFICATION.md` may define protocol states, actors, public policy presets,
   authority combinations, terminal outcomes, schemas or normative time partitions.
2. Only `ATP_RELEASE_SECURITY_GATES.md` may say whether a release gate is open or closed.
3. Derived documents may quote or link normative rules, but must not introduce a second enum,
   invariant namespace, deadline rule or release verdict.
4. Integration and product documents may describe UX or vendor flows, but those flows have no
   protocol authority unless the normative specification and Solidity explicitly grant it.
5. Historical formal, audit and deployment artifacts are evidence tied to their recorded cutoff.
   They are never current protocol specifications.
6. Any conflict blocks release until the normative document, source, tests and derived maps are
   reconciled in one change set.

## Canonical update procedure

For a protocol-semantic change:

1. update the normative specification;
2. update Solidity/interfaces and EIP-712/hash golden vectors;
3. update the source-linked Stage Machine;
4. update tests, Threat Model and Conformance Matrix;
5. invalidate affected evidence in the Release Security Gates document;
6. regenerate compiler, bytecode, deployment and formal artifacts before closing a release gate.

Vendor capability changes belong only in a dated vendor runbook outside the protocol
specification. Product presets belong in application configuration or a product requirements
document, not in the protocol authority set.

## Removed competing specifications

The following root-level documents were removed during the 20 August 2026 normalization. Their
useful current content was consolidated into the canonical documents above; their original hashes
are retained only for provenance.

| Removed file | Reason | Last SHA-256 |
|---|---|---|
| `ATP_1_Privy_MoonPay_Wallet_Funding_Architecture.md` | Proposed vendor/product architecture mixed with stale protocol semantics | `bd721fc8b19e99109a2972843b968fff0674f8080de1545b46ae850c7210b4bd` |
| `ATP_2_Persistent_Delegation_Prompt_Commerce_Root_First_Funds.md` | Proposed delegation revision duplicated implemented rules and retained removed fields | `cb9b25f1c8a62f94590874d021e6981f554b029626134cfdddd1a31785e09a8d` |
| `ATP_3_Protocol_Core_Specification.md` | Normative draft for protocol/EIP-712 `1.0.0`/`1` and deprecated ResolutionManager | `e8f6302869d2fcb06ea291d63d83e827e857ed7d235836c9be5a6abf874032ea` |
| `ATP_4_V3_to_ATP_Migration_Verification_Security_Gates.md` | Stale 1.0 migration/gate taxonomy and obsolete size/manager assumptions | `e23c4bc038cfb3bb584c0b154daf725daa39165203055b2b4f023f57d1f7cbb7` |
| `ATP_CAEM_Native_Architecture_Migration_Spec.md` | Proposed V3 rewrite architecture superseded by the implemented v2.1 graph | `7665c57ae8aa608b24aad29b57c2eefeff458232c381b3cd521d5e9fc243d717` |
| `ATP_v2_Decision_Freeze_Implementation_Spec.md` | Accurate transition design but duplicated normative, test and live release-status ownership | `b7ebadd658f3cc530fdfca5fb68c6307c2ff3de693c4fe4c3a4e7fa375032299` |

Do not recreate these names as redirects or historical copies inside the active documentation
tree. The hash record is sufficient to identify a prior copy held outside this workspace.

## Historical evidence boundary

Files under `formal/`, `deployments/` and dated audit/report paths may intentionally describe an
older candidate. Their own cutoff and supersession notice control interpretation. They must not be
linked as current semantics from the canonical documents above.

ATP `2.4.0` implements the approved R-A independent award: immutable 2-of-3 committee, fixed
Tn + 14-day eligibility, pre-Tn mixed-route cutoff, expanded authority/case commitments and final
route 9. The v2.3 admission, separate fee claims and metadata boundaries remain in force.
Earlier v2.1, v2.2 and v2.3 local checkpoints are superseded for the current candidate; their recorded dates and original
formal/deployment files remain historical. Current evidence disposition belongs only to
[`ATP_RELEASE_SECURITY_GATES.md`](ATP_RELEASE_SECURITY_GATES.md).
