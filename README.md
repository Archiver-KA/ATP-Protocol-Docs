# ATP Protocol Docs

Documentation and retained evidence for the [ATP Protocol implementation](https://github.com/Archiver-KA/ATP-Protocol).

This repository contains a snapshot of the documentation available in the ATP workspace on 5 November 2026. Source files retain their original bytes, versions, dates and evidence cutoffs. Importing a report does not change its release verdict or turn historical evidence into a current specification.

## Reading order

1. [Documentation authority index](docs/ATP_DOCUMENTATION_INDEX.md)
2. [Normative protocol specification](docs/ATP_PROTOCOL_SPECIFICATION.md)
3. [Stage machine](docs/ATP_PROTOCOL_STAGE_MACHINE.md)
4. [Threat model](docs/THREAT_MODEL.md)
5. [Conformance matrix](docs/CONFORMANCE_MATRIX.md)
6. [Release and security gates](docs/ATP_RELEASE_SECURITY_GATES.md)
7. [Wallet, funding and delegation integration](docs/ATP_WALLET_FUNDING_DELEGATION_GUIDE.md)
8. [TypeScript SDK documentation](docs/sdk/README.md)

The authority index determines which document owns protocol requirements and release status. Its hierarchy and all existing blockers remain in force.

The [ATP 2.5.0 seller-paid SIN fee candidate](docs/ATP_V25_STABLECOIN_SIN_FEE_CANDIDATE.md)
summarizes the USDT/USDC ordinary release option across EVM and Solana.

## SDK documentation — 6 November 2026

The [English SDK documentation](docs/sdk/README.md) covers the 0.1.0 TypeScript
candidate for ATP 2.4.0, including usage, API, architecture, code review and
verification records. It points to the exact committed implementation and is
non-normative integration guidance.

This SDK documentation was authored after the 5 November evidence import and is
not part of the frozen `IMPORT_MANIFEST.json` inventory. The retained imported
files, their evidence cutoffs and the protocol release verdict remain unchanged.

## 6 November 2026 update: formal continuation and bug hunt

- [Internal bug hunt](audit/bughunter-2026-11-06/README.md) using the Claude-BugHunter
  web3-audit method: **BH-01 Medium, BH-02 Low, BH-03 Low**, each reproduced by a passing
  Foundry PoC on unchanged source. See [FINDINGS.md](audit/bughunter-2026-11-06/FINDINGS.md).
- [Vault timeout re-decision](formal/atp-v24/timeout-requery/README.md): 13 of 16 retained
  Halmos unknown queries `unsat`, none `sat`, 3 open; plus the first execution of the prepared
  TwoAtom snapshot.
- [Release gates](docs/ATP_RELEASE_SECURITY_GATES.md) Section 5.7: **G4 reopened** by BH-01;
  G5 remains BLOCKED; production promotion remains blocked.

These files were copied from implementation commit `7e176ca` and are listed with byte length,
SHA-256 and the original import digest (`importManifestSha256`, null for new files) in
[IMPORT_SUPPLEMENT_2026-11-06.json](IMPORT_SUPPLEMENT_2026-11-06.json).
`IMPORT_MANIFEST.json` is not rewritten, so its digests for the three updated documents and the
re-executed run directory describe the 5 November snapshot.

## 9 November 2026 update: specification aligned with BH-01/02/03 remediation

The normative specification, stage machine, threat model, conformance matrix and wallet guide were
revised to match the remediated implementation at commit `ba2491a`:

- creation binds a nonzero `quantity` to `assetIdFor(rootSeller, objectRef)` under the config's
  AssetRegistry (BH-01);
- admission and settlement are documented as accepting exactly the `SIN`/150 and
  `SUPPORTED_STABLECOIN`/250 fee snapshots (BH-02); and
- authority endpoints are documented as deployed contracts that cannot be EIP-7702 delegated EOAs
  (BH-03), with conformance rows ATP-C55 to ATP-C57 added.

These edits align documentation with implemented behavior. They do not re-open, close or re-verdict
the 6 November release gates; [release gates](docs/ATP_RELEASE_SECURITY_GATES.md) remain the sole
authority for release status.

## Contents

| Directory | Material |
| --- | --- |
| `docs/` | Protocol specifications, integration guides and implementation plans |
| `audit/` | Audit reports, findings, reproducibility inputs and results |
| `formal/` | Formal models, proof/replay reports, harnesses and retained evidence |
| `reports/` | CAEM readiness, domain modeling and related review records |
| `deployments/` | Dated testnet manifests, verification reports and transaction evidence |
| `dashboards/` | Internal working documents for the ATP dashboards (plans, builder rules, protocol digests, the sinera-app survey). Non-normative |
| `tests/` | Supporting formal harnesses referenced by the evidence |
| `scripts/offchain/README.md` | Original offchain metadata tooling documentation |
| `SOURCE_README.md` | Unmodified README from the implementation repository |

Evidence directories include frozen source snapshots, scripts, logs and archives needed to interpret their dated records. They are retained evidence; the current implementation is maintained in the code repository.

## Provenance and verification

[IMPORT_MANIFEST.json](IMPORT_MANIFEST.json) records the implementation commit, every imported path, byte length and SHA-256 digest. The `destination` field is present when an imported file was renamed. Four embedded submodule `.git` pointer files are retained as `.git-reference.txt` so Git can store them as ordinary evidence files. `.gitattributes` disables line-ending normalization so the recorded bytes are preserved in Git.

For each manifest entry, compute SHA-256 over the file at `destination` if present, otherwise `path`, and compare both its byte length and digest. The manifest covers imported source material; this repository README, Git configuration files and the manifest itself are new navigation/provenance files.

The import excludes local environment files, Python bytecode caches, active process locks and downloaded compiler executables. Excluded items are listed by path and digest in the manifest. Installed tools, wallet credentials and the source workspace's `.audit-tools` directory are outside the documentation import scope. Original evidence archives and compiler outputs remain included.

The historical `ATP-pre24` archive referenced by [the local archive index](docs/LOCAL_ARCHIVE_INDEX.md) was unavailable at import time and is not included. Existing links into that archive retain their historical meaning. Relative links into implementation paths such as `src/` and `test/`, and absolute workspace paths in older reports, refer to the implementation workspace; use the linked code repository and the source commit in the manifest for that context.


## 11 November 2026 update: developer portal, SDK pin sync and BH closure record

These files are new and non-normative. They do not change the release verdict
(`LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED`), close or re-verdict any gate, or modify
`IMPORT_MANIFEST.json`, `IMPORT_SUPPLEMENT_2026-11-06.json` or any retained evidence.

- [Developer portal](docs/developer/README.md): the five developer surfaces (documentation,
  code examples, network explorer, interactive playground, developer dashboard) with status and
  reading order. Only documentation and EVM examples exist; explorer and playground are specified,
  and the dashboard is planned.
- [Unified developer platform plan](docs/developer/ATP_UNIFIED_DEVELOPER_PLATFORM_PLAN_VI.md)
  (Vietnamese): Solana client parity first, then a unified access layer, with four explicit gates.
  Gate (a) is met on a branch pending merge; (b) is in progress; (c) and (d) are not met.
- [SDK pin sync, 11 November](docs/sdk/pin-sync-2026-11-11.md): the move from `bc2891f`/`188cb3e` to
  `ba2491a`/`96103c0` (SDK branch commit `9a0c40e`, CI run 43061521006 green, not merged or
  published), with pointer notes added to the SDK README, API reference and getting-started pages.
- [EVM code examples](docs/developer/examples/README.md): read, prepare/simulate and readback;
  type-checked against the SDK built at `9a0c40e`, not executed against a chain.
- [BH-01/02/03 closure record](audit/bughunter-2026-11-06-closure/BH_CLOSURE_2026-11-11.md):
  implementation-level record of fixes, regression tests and unfixed reviewer observations. Gate G4
  status remains owned by the release gates document.
- [Documentation verification](docs/developer/documentation-verification-2026-11-11.json): SHA-256
  of each new or changed file and relative-link check counts.

- [Solana SDK documentation](docs/sdk-solana/README.md): the 0.1.0 `@sinera/atp-solana-sdk`
  candidate for the ATP 2.4 Solana program, with [Solana examples](docs/developer/examples/README.md)
  that are type-checked but not executed. The Solana program is not deployed, has had no external
  audit and has no production approval, and the SDK has never executed against the compiled program
  or a validator. The 11 November audit campaigns ran on the native processor and against the SBF
  bytecode in CI; see the
  [verification record](docs/sdk-solana/verification-and-implementation-record.md) for what ran and
  what is still lacking.

## 12 November 2026 update

- [SDK pin sync and contract follow-up, 12 November](docs/sdk/pin-sync-2026-11-12.md): source pin
  moved to ATP-Protocol@`8782011` (shared authority and fee-rule libraries, SIN fee-snapshot
  validation at config activation; bytecode changed, ABIs unchanged). CI run 43142188454 green at
  `1c8fc15`; not merged or published.
- The [BH closure record](audit/bughunter-2026-11-06-closure/BH_CLOSURE_2026-11-11.md) has a
  12 November addendum listing which residual observations were fixed and which were kept.
- [Solana SDK runtime verification, 12 November](docs/sdk-solana/runtime-verification-2026-11-12.md):
  the SDK has now executed against the compiled SBF program on a real `solana-test-validator`
  (Agave 4.4.1) through real RPC, in the gating CI job `sdk-runtime` (green run 43227800679 at
  `a81eb6f`; evidence transcribed from run 43226432970 at `d48faf7`): 14 flows, 60 transactions.
  The SDK's `executableSha256` is the SHA-256 of the `.so` with trailing zero bytes trimmed, not the
  raw file hash. Still not verified: `finalize_award`, exact deadline cut-offs, delegate-performed
  transitions, off-curve roots, reorgs, wallet adapters and public clusters. The Solana program is
  still not deployed, has no external audit and no production approval; nothing is merged. The
  Solana code examples remain type-checked only. This supersedes the statement in the 11 November
  section above that the SDK had never executed against the compiled program or a validator.

Non-normative; the release verdict and retained evidence are unchanged.
- [Merge status, 12 November](docs/developer/merge-status-2026-11-12.md): the EVM, Solana and
  documentation pull requests are merged to `main`, with CI green on `main` for the two code
  repositories. Statements in earlier sections that the work is "not merged" describe the state at
  their date. Nothing is published to npm and nothing is deployed.

## 15 November 2026 update

Non-normative; the release verdict and retained evidence are unchanged.

- [Solana CI toolchain pin, `finalize_award` and an abandoned fork, 15 November](docs/sdk-solana/award-runtime-2026-11-15.md):
  CI on `main` of the Solana repository was red at `c0774b2` because the workflow followed Rust
  `stable`, and 1.100.0 does not compile `solana-client 1.18.26`; the host toolchain is now pinned
  to 1.99.1 (pull request #2, merged as `fdba698`). `finalize_award`, listed as unverified since
  12 November, has run through the SDK on a local `solana-test-validator` after its Clock was
  advanced 14.93 days by a slot-warped snapshot: refused before the delay, two awards settled after
  it. A rollback of the validator's ledger below a confirmed transaction made the SDK report
  `REORG`, `STALE_BLOCK` and `OUTCOME_UNKNOWN`, which earlier pages list as mocked only. The first
  CI runs of the warp failed on the hosted runner's open-file and locked-memory limits; both were
  reproduced and the scripts now raise them. The page also corrects three earlier statements (the Rust version of the recorded CI runs,
  "nothing is merged" on the Solana pages, and "the validator's Clock cannot be advanced") and
  updates `sourceCommit` in the Solana documentation verification from `a81eb6f` to `fdba698`.
  Still open and not closed by this work: external audit, production approval, devnet or mainnet
  execution, forks between validators and a broadcast dropped in transit, and a formal proof of the
  Solana port.
