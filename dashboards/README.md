# Dashboard working documents

Internal working documents for the two ATP dashboards. They are kept here, not in the dashboard repositories, which carry only user guides and run instructions.

These documents are **non-normative**. They do not define protocol semantics and do not change any release verdict. Protocol requirements belong to [`docs/ATP_PROTOCOL_SPECIFICATION.md`](../docs/ATP_PROTOCOL_SPECIFICATION.md); release status belongs to [`docs/ATP_RELEASE_SECURITY_GATES.md`](../docs/ATP_RELEASE_SECURITY_GATES.md). Where a digest here disagrees with those, the digest is wrong.

| Folder | Repository | Audience of the product |
| --- | --- | --- |
| [`atp-dashboard/`](atp-dashboard/) | Working repository `Archiver-KA/ATP-Dashboard`; published from `Archiver-KA/ATP-Explorer`, a new repository with a new history | ATP Explorer: a public read-only view of the protocol on a network. The release record and audit material were removed from its source on 13 November 2026 and are kept in `release-record-export/` |
| [`atp-dashboard-client/`](atp-dashboard-client/) | `Archiver-KA/ATP-Dashboard-Client` | Developers building on ATP: their own records, plus creating Atoms and delegation sessions |

## atp-dashboard

| Document | Content |
| --- | --- |
| [`PROTOCOL_BRIEF.md`](atp-dashboard/PROTOCOL_BRIEF.md) | Digest of the protocol documents for people building dashboard pages, including the release status as recorded on 2026-11-06 and the UI invariants the fixtures are checked against |
| [`PAGE_BUILDER_GUIDE.md`](atp-dashboard/PAGE_BUILDER_GUIDE.md) | Rules every page follows: design system, data, states, ownership, verification |
| [`DEVELOPMENT_NOTES.md`](atp-dashboard/DEVELOPMENT_NOTES.md) | Stack, folder map, design-system provenance, screenshot tooling |

## Both dashboards

| Document | Contents |
| --- | --- |
| [`SDK_SYNC_2026-11-12.md`](SDK_SYNC_2026-11-12.md) | The EVM and Solana SDKs at their latest commits checked against both dashboards, and the conflict between the developer platform plan and the portal's send path |

## atp-dashboard (ATP Explorer)

| Document | Contents |
| --- | --- |
| [`review-2026-11-13/`](atp-dashboard/review-2026-11-13/README.md) | Internal security review of the explorer before it is made public: six findings, the leak of the release record through a static file, and their dispositions |
| [`release-record-export/`](atp-dashboard/release-record-export/README.md) | The release gates, findings, conformance rows and notes as the explorer held them, exported before they were removed from its source |

## atp-dashboard-client

| Document | Content |
| --- | --- |
| [`CLIENT_PORTAL_PLAN.md`](atp-dashboard-client/CLIENT_PORTAL_PLAN.md) | Product decisions, architecture, page list, scope of the first version, what is needed from the Sinera side |
| [`SINERA_APP_SURVEY_2026-11-12.md`](atp-dashboard-client/SINERA_APP_SURVEY_2026-11-12.md) | What `sinera-app` provides for a developer portal, read from its code: identity, wallets, API keys, HTTP surface, CAEM and the commit modules, ATP integration |
| [`DOMAIN_TAB_SURVEY_2026-11-12.md`](atp-dashboard-client/DOMAIN_TAB_SURVEY_2026-11-12.md) | What `sinera-app` provides for the Domain section (templates, Plan lifecycle, listings, embedding, authentication) and the design that follows |
| [`OFFER_STORE_DESIGN_2026-11-13.md`](atp-dashboard-client/OFFER_STORE_DESIGN_2026-11-13.md) | Keeping offers on a server: the table that is prepared, and the address proof, routes and store still to build |
| [`review-2026-11-12/`](atp-dashboard-client/review-2026-11-12/README.md) | Internal security review of the portal: findings, class sweep, rejected candidates and reproduction scripts |
| [`PORTAL_BUILDER_NOTES.md`](atp-dashboard-client/PORTAL_BUILDER_NOTES.md) | Rules for building portal pages: sessions, scoped data, write safety, testing without real sends |
| [`PROTOCOL_BRIEF.md`](atp-dashboard-client/PROTOCOL_BRIEF.md) | The protocol digest without the release and audit sections |
| [`DEVELOPMENT_NOTES.md`](atp-dashboard-client/DEVELOPMENT_NOTES.md) | Identity code map, what has and has not run against the real services, the local API stand-in and the code it mirrors |

The page builder guide in `atp-dashboard/` applies to both repositories.
