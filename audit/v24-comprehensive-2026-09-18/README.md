# ATP v2.4 comprehensive review and testnet work

User objective: **Kiểm tra toàn diện ATP, formal; mục tiêu không có lỗ hổng có thể
bị khai thác; sau khi hoàn tất deploy BSC testnet.** This objective remains active.
The fresh ATP v2.4 stack and three supporting authority wallets are deployed on chain 97.
All 45 main receipts are finalized, complete runtime bytes match for all 19 contracts, and
505 finalized state checks passed. Core creation remains paused; 21 diagnostic control checks and 177 role-history checks
also passed. The broadcaster retains no role in the six AccessControl modules. No completed whole-protocol proof or
zero-vulnerability conclusion is claimed by this work directory.

The previous goal work made concrete progress: it established current R-A semantics,
revalidated the existing evidence, identified obsolete formal models and prepared
the fresh v2.4 inventory. Historical v1/v2.1/v2.2/v2.3 results are not silently reused
as v2.4 proofs. Production `src` remains unchanged by the current review lanes.

## Evidence and remaining work

| Requirement | Current evidence / next obligation |
|---|---|
| Exact current source/specification/ABI scope | [F24-0 structural map](../../formal/atp-v24/source-map/README.md): 34 sources, 67 compiler units, 16 deployment modules, 79 mutators and 219 public reads; every semantic entry remains explicitly unproved. |
| Existing local regression/static evidence | [R-A verification manifest](../results/v2.4-ra-2026-09-18-verification.json): 340 unique Solidity tests, 21 Python metadata tests and complete 66-item static triage. Its source/artifact integrity was rechecked; local review is not an independent external audit. |
| CI-strength testing | [Completed campaign](ci-strength/README.md): all ten existing fuzz tests passed at 5,000 runs each; both AssetRegistry invariants passed at 1,000 × depth 500, 500,000 calls and zero reverts each. The evidence validator rechecked all 385 source/config files and retained artifacts. The two invariants use the same seed/action metrics. The 328 default unit tests retain their prior bound evidence. Broader composed invariants remain separate work. |
| Compiler/dependency conditions | [Applicability review](dependencies/REVIEW.md): current published compiler-bug conditions reviewed, full compiled OpenZeppelin closure compared to pinned v5.0.2 archive, source graph/provenance evidence retained. No compiler-correctness theorem is implied. |
| R-A time/actor/finality model | [F24-1 finite model](../../formal/atp-v24/model-ra/README.md): 57 named CTL checks and 15 semantic model mutations; no fairness assumptions. Source anchors are mapped, not proved equivalent. |
| Economics and accounting mathematics | [F24-2 arithmetic](../../formal/atp-v24/economics/README.md): 40 expected outcomes over the full uint256 value domain and all four current rates. Exact-token/Math semantics and implementation refinement remain explicit obligations. |
| Independent checking of new evidence | [Review/replay](../../formal/atp-v24/reviews/source-map-agent/REVIEW.md): all 40 SMT results reproduced, all premise sets satisfiable, reported mapping/provenance/freeze corrections verified. This is a separate agent's bounded evidence review, not an independent security organization certifying ATP. |
| Production authority execution | [Award source run](../../formal/atp-v24/source-proof-award/README.md): 12 scoped symbolic checks pass; the trailing-byte rule retains a counterexample. All 13 have normal-terminal model-SAT witnesses, with no blocked paths/loop cutoffs. The [concrete EVM replay](../../formal/atp-v24/source-proof-award-replay/README.md) passed all four tests, covering 768 suffix/digest cases plus the reported zero suffix. This finite result does not relabel the symbolic failure as a formal pass. Its artifacts and unchanged source bindings were rechecked on 20 September. |
| Custody and composed state changes | [Vault run review](../../formal/atp-v24/reviews/vault-run/REVIEW.md) confirms nine raw PASS verdicts, one principal/three-fee TIMEOUT, one interrupted two-Atom check and one unreached check at the 3,600-second wall cap. The whole original symbolic run remains incomplete. A [separate unchanged-source WrongEngine run](../../formal/atp-v24/toolchain/halmos/runs/20260920T141747537044Z-vault/worker-status.json) passed with one normal SAT witness and no blocked paths or loop cutoffs. All [43 concrete Vault witnesses](../../formal/atp-v24/source-proof-vault-replay/README.md) passed, covering presence patterns and selected maximum-value boundaries. All [25 concrete composition cases](../../formal/atp-v24/source-proof-composition-replay/README.md) passed; a separate retained-artifact validation resolved the runner's source-only import-alias handling without rerunning EVM or overwriting its original failed postprocessing report. All [six source-import composition predicates](../../formal/atp-v24/toolchain/halmos/runs/20260920T141636049911Z-composition/worker-status.json) passed on 20 September with six normal-path SAT witnesses, unchanged source/tools and no blocked paths or loop cutoffs. The finite companion supplies the separately recorded 25 concrete cases; neither lane proves arbitrary configurations or token behavior. The [bounded source-run review](../../formal/atp-v24/reviews/scoped-source-runs/REVIEW.md) independently records 42/82 checks for the scoped Vault/composition runs. These finite cases do not close full-domain proofs or wider delegation, receipt and metadata obligations. |
| Formal tool capability | [Private Halmos setup](../../formal/atp-v24/toolchain/halmos/README.md): offline smoke passed for pinned Halmos/Z3/Python/Forge/solc. Network-isolated execution is available without Docker. Setup itself proves no ATP property. Historical whole-Kontrol capacity gate is still unmet. |
| Compiler/artifact reproduction | [Independent Linux replay](../../formal/atp-v24/compiler-replay/REPLAY_STATUS.md) reproduced complete creation/runtime bytes and raw metadata for all 16 modules against both retained references. The derived standard JSON preserves source/settings and removes four documented Foundry driver fields. Strict JSON comparison remains failed: all 656 ABI entries are identical but reordered; three empty immutable-reference maps are omitted in Foundry artifacts. These representation differences are separately diagnosed without rewriting the failed raw comparison. The [new deployment linkage](../../deployments/bsc-testnet-v24/README.md) now separately matches complete outer CREATE inputs and all 19 deployed runtimes; it does not turn strict JSON reproduction into a PASS. |
| Concrete chain-97 configuration and signer control | [Deployment preparation](../../deployments/bsc-testnet-v24/README.md), local read-only wallet inventory and token-candidate evidence. User authorized reuse/copy of test credentials from the named legacy workspace; no key values are recorded in these public artifacts. The public identity plan selects three distinct authority contracts under one Seller controller and a separate broadcaster. All three helper wallets and all 16 protocol modules are now deployed; the 21 diagnostic owner/signature checks and 177 historical role checks passed, with one effective authority controller. The 505 state checks confirm the selected public configuration. |
| BSC compiler-target context | [Five live opcode observations](../../deployments/bsc-testnet-v24/evm-target-evidence/README.md) passed with read-only calls at a finalized chain-97 block, consistent with published Chapel fork configuration. The exact main deployment simulation and successful 45-transaction broadcast now provide additional concrete constructor/gas observations on chain 97. |
| Deployment and readback | [Fresh deployment](../../deployments/bsc-testnet-v24/README.md): 45 successful finalized receipts, nonces 15 through 59; exact 15 outer constructor inputs, 19 complete runtimes and 505 state checks passed. [Independent transaction review](../../formal/atp-v24/reviews/protocol-transactions/REVIEW.md) contains 648 simulation checks; [published-receipt review](../../formal/atp-v24/reviews/protocol-deployment-receipts/REVIEW.md) separately confirms exact body/manifest consistency. The [21 diagnostic owner/signature checks](../../deployments/bsc-testnet-v24/authority-control-20260920.json) passed with no transaction submitted. The [archival role-history run](../../deployments/bsc-testnet-v24/protocol-role-history-20260920-publicnode.json) passed 177 checks over 36 events and 17 role groups, including six predeployment code-absence checks and exact final allowlists. Activation/canaries/soak remain pending. |

## Current deployment facts

- The user authorized deployment **after** comprehensive verification. Another
  generic deployment-permission question is not required.
- Selected test secrets were copied to a git-ignored local directory; the source
  file's default chain was Base Sepolia. Read-only use of its explicitly named BSC
  endpoint confirmed chain 97 and recorded finalized-block wallet balances/code.
- Four source key fields represent only three different EOAs; the primary key and
  smoke Seller key are the same address. The broadcaster cannot be a committee
  member under the current deployment checks.
- The user requested temporarily sharing one wallet across committee seats and the
  fee wallet, then supplied a Desktop file on 20 September whose two public
  addresses match the known Buyer and Seller. The [public identity plan](../../deployments/bsc-testnet-v24/test-identity-plan.json)
  uses three distinct contract wallets under the Seller's ownership, the same fee
  recipient, and a separate broadcaster. This satisfies the distinct-address
  requirement with one effective controller; it does not claim independent arbitrators.
- Historical role labels are not proof of control. Several legacy authority
  addresses have no code on BSC and cannot satisfy the current contract-authority
  constructor requirements.
- Both historical faucet mock tokens currently report six decimals. A fresh exact
  runtime-template comparison found a CBOR-metadata difference; executable bytes
  agree after the declared decimals immutable is patched, but the full mismatch is
  retained as unresolved rather than converted into an exact-match PASS.
- A subsequent [read-only creation check](../../deployments/bsc-testnet-v24/external-token-evidence/README.md)
  matched both complete historical CREATE inputs to live chain-97 transactions,
  successful receipts and canonical creation blocks. Runtime bytes remain
  unchanged. This adds transaction provenance without resolving the retained CBOR
  mismatch or establishing complete external-token role history.

## Evidence rules for continuation

Keep source, model and deployment claims separate. An UNSAT arithmetic query, a
finite CTL invariant, a source-import symbolic result, a Foundry test and a deployed
runtime match establish different facts. No single lane closes the whole objective.

Run heavy compiler/prover jobs serially on this host. Before resuming a process,
poll its recorded live handle rather than launching a duplicate. Preserve failures,
timeouts, unsupported operations and superseded harness attempts. Source changes
invalidate affected evidence and require re-review; do not weaken a claim to obtain
a green result. Testnet configuration with shared controllers must remain labelled
as such and must not be promoted as a production quorum arrangement.

## Continuation — 6 November 2026

| Requirement | Evidence / next obligation |
|---|---|
| Vault formal timeouts | The prepared TwoAtom snapshot was executed (`[TIMEOUT]`, 3 unknown queries, no counterexample). [Re-decision of all 16 retained unknown queries](../../formal/atp-v24/timeout-requery/README.md): 13 `unsat`, 0 `sat`, 3 open. Original runs are not relabelled. |
| Comprehensive bug hunt | [Claude-BugHunter web3-audit sweep](../bughunter-2026-11-06/README.md) over all production source: BH-01 Medium, BH-02 Low, BH-03 Low, each with a passing PoC on unchanged source; 12 rejected candidates documented. G4 is reopened by BH-01 in the [release gates](../../docs/ATP_RELEASE_SECURITY_GATES.md) Section 5.7. |

The objective "no exploitable vulnerability" is therefore **not** met: BH-01..03 require
remediation, regression tests and re-run of the affected formal/CI lanes before redeployment.

