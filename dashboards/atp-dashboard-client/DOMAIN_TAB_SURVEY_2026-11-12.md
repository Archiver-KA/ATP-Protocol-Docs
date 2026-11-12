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

## Design (revised 2026-11-12 by the product owner)

The first design mapped the section onto the Sinera plan and listing routes, for account sessions only. The product owner then decided two things: **"Domain" means the 12 CAEM domain profiles**, and **a wallet session must be able to use the section**. Neither is possible on the Sinera routes (no domain field; account token only), so the section is portal-native and identical in both session kinds. It uses no Sinera route.

| Concern | Decision | Why |
| --- | --- | --- |
| Catalogue | Held in the portal (`src/lib/caem/catalogue.ts`): 12 domains, 18 offer templates, 11 time-policy profiles | No route exposes the domain profiles |
| A template | One payment that can complete or fail on its own; standing arrangements (subscription, framework, master agreement, policy) are not templates | The profiles' own finality guidance |
| Time windows | Prefilled from the profile's recommended value, never below its floor; source-bound windows have no default and are entered by the seller. Execution is always entered | `TIME_POLICY_SAFETY_PROFILE_CATALOG.md`; "source-bound" must not become a plausible number |
| Draft | Saved in the browser (`localStorage`), per network and seller address | The portal has no database and a wallet session has no server identity |
| Active | The seller's wallet signs the offer (EIP-712, portal-level message, no transaction) | Proves which address fixed the terms without any server state |
| Embed code | An `<iframe>` to a public card on the portal, carrying the signed offer in the link; a plain link as the alternative | Stateless; the card verifies the signature on the server before showing a pay button |
| Paying | The card opens the portal's Create Atom flow with the terms fixed by the verified offer; the buyer is root buyer and payer | Reuses the prepared, simulated, wallet-sent creation path |
| Seller consent | Acceptance mode is always seller acceptance: the seller accepts each Atom on-chain | The seller cannot pre-sign an intent for an unknown buyer |
| Withdrawal | Not possible: a signed link works until `validUntil` (at most 90 days). Not accepting is the seller's remedy; unaccepted Atoms expire and refund | Consequence of having no server state |

### Second revision, 12 November: templates from the Sinera app

The product owner reviewed the derived catalogue and decided that the templates must be **the Sinera app's own commit templates**, not a catalogue derived from the domain profiles. The twelve domains stay as the grouping and filter. Built at ATP-Dashboard-Client `92601ca`:

- The ten templates of `sinera-commit-templates` 1.2.0 are mirrored as data (`src/lib/caem/catalogue.ts`). A script compared every template with `supabase/functions/server/sinera-commit-templates.ts` at `50fa6e6`: ids, versions, titles, summaries, categories, CAEM routes, commits, and for each item its commit, title, object, unit, quantity rule, default quantity, meter, planned days, period and predecessor. All ten match. They are not fetched, because the route that lists them takes only the account token and a wallet session has none.
- An offer is version 2: one or more items, each one payment and one Atom, with shared windows, completion and dispute rules. Prices are in a token of fee class `SUPPORTED_STABLECOIN`, as the Sinera app prices in USDT or USDC.
- Item quantity and unit are descriptive and signed; the Atom's on-chain quantity stays zero, because an inventory Atom needs a registered asset.
- The order of items is not enforced on-chain; the seller declines an out-of-order Atom by not accepting it.

What is still derived, and so still for review:

- Which domain each template is filed under: `ecommerce`, `b2b-lots`, `escrowed-exchange` under product and procurement; `service`, `freelance`, `sample-test` under general services; `subscription` under subscription and SaaS; `api-metered` under API; `compute` under compute. Seven domains have no template.
- Which time-policy profile each template starts from. The Sinera templates carry planned days only; acceptance, reacceptance and challenge windows come from the CAEM profiles (`PHYSICAL_GOODS_STANDARD_V1` for `ecommerce` and `escrowed-exchange`, `COMPLEX_GOODS_SOURCE_BOUND_V1` for `b2b-lots`, `FIXED_PRICE_SERVICE_STANDARD_V1` for `service`, `freelance` and `sample-test`, `SAAS_SERVICE_PERIOD_V1`, `API_METERED_USAGE_PERIOD_V1`, `COMPUTE_CLOUD_SERVICE_PERIOD_V1`; none for `blank`).
- The mirror has to be refreshed by hand when the package releases a new version.

The "Derivations to review" below describe the first, withdrawn catalogue and are kept for the record.

### Derivations to review

These are choices made while writing the catalogue, not statements found in the skill:

- The mapping of each domain to a CAEM commercial template. The skill routes time profiles by commercial model, but does not assign a commercial template to construction, insurance, RWA, lease or framework; those use `ESCROWED_EXCHANGE` or `B2B_BASIC` by analogy.
- The set of templates per domain (for example "Deposit" under lease and rental, "Workload execution" under compute).
- Domain 12 has one template, "Bounded work period", with a mandatory acknowledgement; confidentiality has none because the profile classes it as not atomisable.
- `ATOMIZE_CONTRACT` is not offered: it needs a source contract and clause classification, which the portal does not do.
- The profile catalogue targets ATP 2.1.0; the four window names are the same in 2.4.0, which the portal runs on.

### Known limits

- Saved offers do not sync across browsers or devices, and clearing site data loses the list (an active offer's link keeps working). A server store behind the same interface needs a database and wallet-authenticated writes; not built.
- The portal does not offer the seller's accept action; the seller accepts with their own integration.
- A contract-wallet (ERC-1271) seller is verified through an RPC call; when the RPC is unreadable the card says the offer could not be verified and shows no pay button.

### Built and verified (commit `6ffb71b` of ATP-Dashboard-Client)

- `/domains` with Templates, Drafts and Active; setup at `/domains/new` and `/domains/[offerId]`; the card at `/embed/offer`; checkout at `/atoms/new?o=`.
- `scripts/verify-offer.mjs`: codec round trip, a tamper test over every field, expiry, validity over 90 days, windows below the floor, empty source-bound windows, unadmitted token, unknown network, chain mismatch, unreadable RPC reported as "could not be verified", and an offer-built creation request simulating successfully for the recorded funded buyer.
- Browser runs with mock wallets (a throwaway in-memory key signs; sends are captured and never forwarded): the seller flow end to end, the card valid, tampered, expired and on an undeployed network, the card framed from another origin while other routes refuse framing, and the checkout through a successful simulation and a pretended send.
- Production build: `/embed/offer` sends `frame-ancestors *`; `/`, `/domains` and `/atoms/new` send `frame-ancestors 'none'` and `X-Frame-Options: DENY`.

Not verified: signing in a Sinera account session (the portal says that session cannot sign), a contract-wallet seller against a real contract, the card's button opening a second tab, storage across tabs, and any real broadcast.

One observation on the offer format: the wire version `v` is not part of the signed data, so it is enforced by the codec only. A second version must use a different EIP-712 domain version.

### The first design, kept for reference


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
