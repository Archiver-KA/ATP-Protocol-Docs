# Checkpoint review template

Default status: **DRAFT — COMMIT/PUSH NOT APPROVED**.
Blank fields are not evidence of an executed check or approval.

## 1. Scope and preview

- Checkpoint/task:
- Repository and target branch:
- Base commit:
- Before/after behavior:
- Planned files and reason:
- Public API example and rejected cases:
- Transaction context: chain, Core/config, caller/root/payer/signer, token,
  spender, amount, action and decoded calldata:
- Acceptance criteria:
- Compatibility and review concerns:

## 2. Baseline and RED

- Toolchain, lockfile and artifact digests:
- Baseline command, exit code and log:
- New test IDs and independently sourced expected values:
- Tests-only patch/scaffold and digest:
- Time and snapshot digest before implementation:
- RED command, failed assertion, exit code and log:
- Confirmation that failure is missing behavior, not setup/import/tool failure:

## 3. GREEN and regression

- Implementation patch and digest:
- Same acceptance test and unchanged criteria:
- Command, time, exit code and log:
- Relevant regression and conformance results:
- Source/API/example types, ABI regeneration and package checks:
- API or transaction preview with readback provenance:
- Skipped/unexecuted checks and their limitations:

## 4. Review and fix loop

| Finding                                                  | Effect | Reproducer or existing RED | Fix patch | GREEN/regression |
| -------------------------------------------------------- | ------ | -------------------------- | --------- | ---------------- |
| Record an actual finding, or explicitly state none found |        |                            |           |                  |

- Actual reviewer:
- Caller/signer/domain/proof review:
- Spender/funding/refund/cap review:
- State/deadline/config-history/rounding review:
- Error/reorg/unknown-outcome review:
- Unresolved findings and their impact:

## 5. Final preview

- Complete diff and changed files:
- Base SHA and final patch digest:
- RED → GREEN evidence:
- Regression and review/fix results:
- Final API or transaction example:
- Proposed commit message(s):
- Exact action requested: commit, push or both:

Proceed only on the user's actual approval of this bundle. Test success is not
approval. Do not fill an approval field on the user's behalf. A changed bundle
requires a new preview/check and applicable approval.

## 6. Approval and executed actions

- Exact approval instruction/reference: **NOT YET RECEIVED**
- Approved checkpoint/repository/branch/base/digest:
- Whether push is included:
- File-to-approved-bundle verification immediately before commit:
- Actual commit SHA(s):
- Pushed ref, if approved:
- CI result on the exact pushed SHA:
- If CI fails, the subsequent fix/review record:

Never include private keys, service tokens or environment secrets in evidence.
Merge, package publication and deployment remain separate scopes.
