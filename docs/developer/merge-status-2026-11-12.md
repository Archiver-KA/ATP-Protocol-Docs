# Merge status — 12 November 2026

Non-normative. Pages written on 11 and 12 November describe the EVM and Solana work as sitting on
unmerged branches. That was accurate when they were written. This page records what has since
merged; it does not change the release verdict or any gate owned by the
[release gates document](../ATP_RELEASE_SECURITY_GATES.md).

| Repository | Pull request | Merge commit on `main` | CI on `main` after merge |
| --- | --- | --- | --- |
| ATP-Protocol | #2 | `ac22f16` | Run 43231707370, success |
| ATP-Protocol-Solana | #1 | `3d778b4` | Run 43231749320, success (`host`, `sbf`, `sdk`, `sdk-runtime`) |
| ATP-Protocol-Docs | #2 | `fd057e7` | No CI in this repository |

Merge commits were used rather than squash merges, so the commits cited in these pages
(for example the EVM source pin `8782011`) remain reachable from `main`.

## What "merged" does and does not mean

- The EVM SDK now has green CI on `main` at a source baseline in the repository. The npm package
  is **not published**.
- The Solana program and SDK are on `main`. The program is **not deployed**, has had no external
  audit and has no production approval.
- No deployment is authorized for the promoted operations, and no signing or submission approval
  process exists. Gates (c) and (d) of the
  [platform plan](ATP_UNIFIED_DEVELOPER_PLATFORM_PLAN_VI.md) are unchanged.
- Earlier dated sections and records are left as written; read "not merged" in them as the state
  at their date.
