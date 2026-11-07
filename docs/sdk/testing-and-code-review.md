# Testing and code review

## Required change loop

    Scope and preview
      -> runnable baseline
      -> new acceptance test fails for the missing behavior (RED)
      -> minimal implementation makes that test pass (GREEN)
      -> regression and review
      -> reproduce/fix/retest any finding
      -> final preview with exact patch/base/checksums
      -> explicit user approval
      -> commit and push only the approved scope

Missing tools, dependency/import failures and compiler setup errors do not count
as functional RED. A positive acceptance assertion must fail before the behavior
is added. Negative tests can already pass when a stub throws.

Do not delete, skip or weaken an acceptance test to obtain GREEN. Hash/schema
expectations come from the normative reference, Solidity oracle or independently
checked artifact bytes, rather than the TypeScript function under test.

## What a preview contains

For an SDK, preview means API input/output, typed data, decoded calldata, target
chain/Core/config, caller/root/payer/signer, token, spender, amount and expected
state transition. It does not require a website.

Before code, record scope, acceptance criteria, expected file changes and the
tests to add. Before commit, provide the complete final diff, actual RED/GREEN
and regression results, review/fix record, base SHA and patch digest.
Approval of a design or a passing test is not approval of an unspecified commit.
The [template](checkpoint-review-template.md) captures these fields.

## Commands

From the implementation repository root:

    forge build --sizes --skip test --skip script
    forge fmt --check
    forge lint --severity high
    forge test
    FOUNDRY_PROFILE=ci forge test
    python3 -m unittest discover -s scripts/offchain -p 'test_*.py'

The Python metadata tests require Foundry cast. The default profile uses 512 fuzz
cases and 256 invariant runs at depth 128; ci uses 5,000 fuzz cases and 1,000
invariant runs at depth 500.

From sdk/typescript:

    npm ci
    npm run verify
    npm run test:integration
    npm run test:replay
    npm run check:package

Verification runs format checks, generated artifact reproducibility, strict
source/API/example type checks, acceptance tests and build. The integration
runner starts a local Anvil on a free port and shuts it down afterwards.
It uses real pinned contract artifacts and a test-only ERC-1271 wallet, and
refuses remote RPC URLs.

The package check builds a tarball, installs it in an isolated consumer, imports
it under Node and bundles the consumer for a browser. These checks do not prove
a production wallet, sponsorship provider or application rollout.

## Coverage that matters

| Area                 | Required cases                                                                                                 |
| -------------------- | -------------------------------------------------------------------------------------------------------------- |
| Schema/hash          | Exact width/order/ordinal; Core versus ACM domain; salt identity; canonical dynamic proof                      |
| Funding              | Correct Vault spender, actual payer, Root Buyer refund, exact token accounting                                 |
| Lifecycle            | Acceptance/revision/cancel/completion; strict deadline ownership; zero execution duration; creation-only pause |
| Configuration        | Historical locator/config preservation and prospective activation                                              |
| Delegation           | Root/delegate/operator distinction; masks/scopes/caps/expiry/revocation; no budget restoration                 |
| Executor             | Predicted clone and actual factory/session binding; exact transient allowance; root sweep after revocation     |
| Disputes             | Exact pairs/submitters; mixed cutoff at Tn; award at Tn+14d; stale phase; replay and ERC-1271                  |
| Settlement           | Conserved integer payouts, route fee rounding, fee obligations versus collected cash                           |
| Read/reconcile       | Wrong runtime/chain, reorg, unknown outcomes, payload/sender/emitter mismatch and batch partial failure        |
| Optional projections | Receipt isolation; publisher namespace/revision; exact metadata bytes and supported JSON parity                |
| Package              | Type-level forbidden actions, import side effects, isolated tarball and browser bundle                         |

Use the existing Solidity suites as independent scenarios/oracles. A TypeScript
mock that repeats the same algorithm is not sufficient evidence of Solidity
compatibility.

## Evidence and replay

Original checkpoint previews and chronological RED/GREEN logs are retained in
the implementation's evidence directory. F01 also has before/after snapshot
digests. No claim is made that exact historical preimage snapshots were archived
for every initial checkpoint.

The replay command is a **feature-ablation check of the current tree**. It
disables selected functionality in an isolated copy, confirms the corresponding
acceptance assertions fail, then confirms the current implementation passes.
Its manifest records test/source digests. This checks test sensitivity; it is
not a reconstruction of the original TDD chronology.

The eight committed states were separately verified for build, tests and import.
They are green slices of the implementation after the recorded TDD/fix work,
not commits of failing RED code.

## Commit and release boundaries

The 6 November user instruction approved the SDK commits and a separate English
documentation commit. No additional approval is inferred for merge, npm
publication, deployment, production promotion or future code changes.

Future approval must identify the checkpoint, repository/branch, base, exact
patch/digest and applicable checks. If the base or approved patch changes,
recheck the affected scope and obtain approval appropriate to the new bundle.
Do not use contents API writes that create an unapproved commit just to save
a RED milestone.

CI verifies the pushed commit, but required checks/branch protection are separate
repository settings. The added workflow does not itself configure those rules.
If CI identifies a new defect, record the finding, add a reproducer where
appropriate, fix it and review the new patch.
