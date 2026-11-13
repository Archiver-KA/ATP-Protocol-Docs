# Dashboard status — 13 November 2026

Non-normative. This page follows the [status of 12 November](dashboard-status-2026-11-12.md),
which is left as written. It records what changed on 13 November. It does not change the
release verdict, any gate owned by the [release gates document](../ATP_RELEASE_SECURITY_GATES.md),
or the status of gates (a) to (d) of the
[platform plan](ATP_UNIFIED_DEVELOPER_PLATFORM_PLAN_VI.md).

## What changed

| Subject | State on 13 November |
| --- | --- |
| ATP Dashboard | Converted into **ATP Explorer**, a public read-only explorer. The release record, findings, conformance rows and every reference to internal documents were removed from its source, by decision of the product owner |
| Publication repository | `Archiver-KA/ATP-Explorer`, a new repository with a new history: two commits on top of the repository's initial commit, on `main` at `c0e9928`. **Private.** The working repository `Archiver-KA/ATP-Dashboard` (`main` at `9729ef9`, the same files) keeps the earlier history, which still contains the removed material, and must stay private |
| Licence of the explorer | Apache-2.0 for its own source, copyright Sinera. The vendored SDK tarball states no licence of its own, and the interface shell derives from ReUI components under ReUI's terms. The product owner set the check of those terms aside for now; it is open, and it comes before the repository is made public |
| EVM SDK | `inspectDeployment` (`read.inspect()`) reports every binding comparison of the deployment check; `verifyDeployment` runs on the same code. Pull request #3 of ATP-Protocol, open against `main`, CI passed, not merged. The explorer's Verification page shows the SDK's result and makes no comparison of its own. The tarball it vendors is built from the pull request's head and is to be rebuilt from `main` after the merge |
| Developer portal | Lookups can be handed to the explorer when its address is configured. A database table for keeping offers on a server is prepared and not in use. `main` at `c1608a7` |
| Deployment | Neither application is deployed anywhere |

## Reviews

- The explorer was reviewed internally before publication: six findings (one High, three Medium,
  two Low), all fixed and re-tested on a production build. The High finding was the release
  record reaching every visitor through a static file while its switch was off; it is the reason
  the material was removed rather than hidden. Record:
  [`dashboards/atp-dashboard/review-2026-11-13/`](../../dashboards/atp-dashboard/review-2026-11-13/README.md).
- Two of those faults existed in the same form in the developer portal and were fixed there the
  same day. The portal's own review of 12 November (five Low findings, all fixed) is in
  [`dashboards/atp-dashboard-client/review-2026-11-12/`](../../dashboards/atp-dashboard-client/review-2026-11-12/README.md).

These are internal engineering reviews. They are not independent audits and close no gate.

## For an operator of either application

Both applications limit load per client only when they are told how many reverse proxies stand
in front of them (`ATP_TRUSTED_PROXY_HOPS`). Without it they cannot tell clients apart: a shared
budget and a cap on work at once still bound the upstream reads, but one caller can use the
shared budget up for everyone. The applications must be reachable only through the proxies
counted in that setting.

## Not verified

- Anything against the Sinera account service, a real wallet send, or a real reverse proxy or CDN.
- The explorer or the portal on a public deployment, on a mainnet, or on Solana.
- The explorer's interface shell against ReUI's licence terms.

## What this page does not change

- The verdict stays `LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED`.
- Gates (a) to (d) of the plan keep the status its table and the
  [merge status](merge-status-2026-11-12.md) give them.
- The BSC Testnet record stays dated evidence, not a deployment authorised for real operations.
