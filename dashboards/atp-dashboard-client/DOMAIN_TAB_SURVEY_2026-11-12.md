# Domain section: survey of the Sinera backend and the design that follows

Status: non-normative working document. Survey of `Archiver-KA/sinera-app` at commit `50fa6e6` (2026-11-12), read-only. Paths below are relative to that repository; server modules are under `supabase/functions/server/`.

## Request

Add a "Domain" section to the ATP Developer Portal: a table of CAEM templates; choosing one starts setup steps that end in "active"; saved templates are listed as drafts and active; an embed code can be copied so developers put it on their own website.

## What the backend provides

### Templates

- Ten plan templates are TypeScript constants deployed with the function (`sinera-commit-templates.ts:328-339`), not database rows: `blank`, `ecommerce`, `b2b-lots`, `service`, `freelance`, `escrowed-exchange`, `subscription`, `api-metered`, `compute`, `sample-test`.
- Each has `category` (`blank`, `goods`, `services`, `recurring`) and `caemTemplateId` (one of the CAEM commercial templates `ECOMMERCE_BASIC`, `B2B_BASIC`, `SERVICE_BASIC`, `FREELANCE_MILESTONE`, `ESCROWED_EXCHANGE`, or null). There is **no domain or industry field**.
- `GET /v1/plans/templates` (`sinera-contract-plan-create.ts:137`) lists them with title, summary, category, CAEM id, commit count, Atom count, days, currency and the items whose quantity or price can be set.
- A user sets only `terms` per Atom: quantity, price, currency (USDT or USDC). Terms cannot be changed after the Plan is created.
- The word "domain" in the server means a permission area (`application_permissions.domain` and similar), not a commercial concept. The CAEM atomizer skill under `docs/skills/01_Skills/caem-atomizer/` has 12 "domain profiles" (product and procurement, API, services, compute, construction, insurance, RWA, SaaS, MSA and SOW, framework call-off, lease and rental, employment), but they are reference documents for the skill and are not exposed by any route.

### Plan lifecycle

- Plan status is `draft`, `in-review` or `approved` (`supabase/migrations/20261007062604_contract_plan_persistence.sql:89`). There is no `active` or `archived` state and no delete or archive route.
- Routes, all for the Plan owner: `POST /v1/plans`, `GET /v1/plans`, `GET /v1/plans/:planId`, `POST /v1/plans/:planId/{save,validate,approve}`. Commands carry `{expectedRevision, expectedEventSeq, expectedSourceHash, requestId}`; approve also carries `validationId` and `decisionId`.

### Listings

- A commit listing is `PUBLISHED` or `CLOSED` (`supabase/migrations/20261011140000_commit_listings.sql`). `POST /v1/plans/:planId/listings {listingId, slots, description?}` requires an approved Plan; `POST /v1/commit-listings/:id/close` closes it.
- `GET /v1/commit-listings` and `GET /v1/commit-listings/:id` are **public**: no Authorization header means an anonymous reader (`sinera-commit-listings.ts:162-188`).
- The public page in the web app is `<origin>/#explore/commit/<listingId>`.

### Embedding

- Nothing exists for third-party embedding: no embed, widget, checkout-link, payment-link or pay-button route or table.
- The web app sends `X-Frame-Options: DENY` on every path, so it cannot be framed.
- CORS is a per-deployment allowlist of exact origins (`edge-app.ts`), not per account, so a developer's site cannot call `/v1` from the browser.
- The "agent embed" files in the web frontend embed the Sinera Agent UI into Sinera's own `/agent/` page. They are unrelated.
- Storefront public keys (`snr_pk_`, with `allowed_origins` and scopes `storefront.catalog:read`, `storefront.intent:create`) can be issued, but `authenticateStorefrontKey` is not called by any route yet.

### Authentication

- Every template, Plan, offer, listing and run route accepts only the Privy access token. Personal keys, organization keys and storefront keys are refused. The only exception is the public listing reads.

## Design that follows

| Concern | Decision | Why |
| --- | --- | --- |
| Who can use it | Sinera account session only; a wallet session sees why it is unavailable | The plan API takes only the account token, and the two session kinds stay separate |
| "Domain" | The template `category`, shown as a column and filter, with the CAEM route beside it | It is the only grouping the API returns |
| Draft | A Plan with no published listing, showing its real status (draft, in review, approved) | These are the real states |
| Active | A Plan with a `PUBLISHED` listing; activating publishes a listing | The backend has no "active"; a published listing is the only state a buyer can reach, and it has a public read |
| Embed code | An `<iframe>` to a public page hosted by the portal that shows the listing as a card and links to the listing on Sinera; a plain link as the alternative | The web app cannot be framed and `/v1` cannot be called from other origins. The portal reads the public listing server to server |
| Buying | Happens on Sinera in a new tab | No route accepts an order from a third-party origin |

## Needed from the Sinera side

- For an in-page checkout: a route that accepts a storefront public key (`storefront.intent:create`) from an allowed origin. Until then the embed can only display and link.
- The web app address per environment (`NEXT_PUBLIC_SINERA_APP_URL` in the portal).
- As before: the Privy app id, the `/v1` base URL, and the portal's origin on the CORS allowlist and in the Privy app's allowed origins.
- A decision on whether a domain or industry field should exist on templates, if the section is meant to group by the 12 CAEM domain profiles.

## Not verified

Everything about the real service. The portal is developed against the local stand-in API only.
