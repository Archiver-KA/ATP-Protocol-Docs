# Actual archival role-history evidence review — 2026-09-20

**Result: `RETAINED_ARCHIVAL_ROLE_EVIDENCE_MATCHES`, 260 checks match.** This is an offline review of the retained successful report, with no new RPC, compiler, prover, signing, broadcast, or production-source changes.

- Reviewed report: `deployments/bsc-testnet-v24/protocol-role-history-20260920-publicnode.json`, SHA256 `c9525229bb24b6847dd7ab26bb52d6cb9a1d77d89951ef1810e71a57f2c648e8`.
- [Review result](runs/20260920T154805033868Z/result.json), SHA256 `9230d098783195a9899bbbc9396386ca4e87b459c402e19a21bced5ecaf2cd46`.
- [Reproducible offline reviewer](review_actual.py); executed reviewer bytes and bindings are retained with the result.

The successful report uses `HISTORICAL_CODE_ABSENCE`, with `historicalCodeAbsenceChecked=true` and six recorded predeployment `eth_getCode` results equal to `0x`. It does not substitute the optional CREATE freshness mode. The offline review validates all 36 retained events against 30 receipts and independently reconstructs 17 role groups and their role admins. Membership agrees with the exact deployment allowlists, including empty SETTLER roles and removal of the broadcaster from every role group. All 177 original check rows are present, unique, successful, and consistent with the reconstructed expectations.

The retained snapshot is block `0x7e09b9b`, hash `0xfee156d62f6a8c5dfff705307ec2186d9ed31998fcbeae81f441cc1bce078529`. Recorded receipt/canonical-block/finality checks and the public-input, manifest, verifier, deployment-source and encoder hash bindings agree. The review confirms current bindings without executing the encoder.

This conclusion establishes consistency and replayability of the retained provider evidence. It is not an independent network attestation of log completeness, historical state or finality. Scope is the six audited protocol modules and their AccessControl roles at the recorded snapshot; external-token roles, authority operational independence, later changes, runtime equivalence and end-to-end transaction behavior require their separate evidence. The failed CREATE-mode attempt remains failed and preserved.
