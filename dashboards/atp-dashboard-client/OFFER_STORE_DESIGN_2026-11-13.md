# Keeping offers on a server: what is prepared and what is left

Status: non-normative working document, 13 November 2026.

## Decision

The product owner decided on 12 November that offers should be kept in a Supabase project instead of only in the browser. Creating the project needs the owner's cost confirmation, which could not be given from the app in use that night, so the project does not exist yet. The owner then said to create it later and continue with other work.

## Prepared (ATP-Dashboard-Client `a6f1aea`)

- `supabase/migrations/20261113000000_portal_offers.sql`: the table `portal_offers`.
- `supabase/tests/portal_offers.test.sql`: its checks. Both were run on a local PostgreSQL 16 with roles named as in a Supabase project; all checks pass.

What the table enforces, whatever the portal does:

| Rule | How |
| --- | --- |
| The public roles reach nothing | Row level security on and forced, no policy, privileges revoked |
| Shapes and sizes | Checks on id, network, seller, status, template, signature; form and offer at most 32 kB each |
| A draft has a form; a signed offer has the offer, its signature and an activation time | Checks |
| The stored offer names the same id, network and seller as its row | Check |
| A signed offer never changes, and never becomes a draft again | Update trigger |
| A row never moves to another seller or network | Update trigger |
| A signed offer is withdrawn, not deleted; a withdrawn one stays withdrawn | Triggers and a check |
| At most 200 offers per seller per network | Insert trigger |

The portal still validates an offer and verifies its signature before it writes; the table does not repeat those rules.

## Not built

Nothing in the portal reads or writes the table. Left to build, and to test against a real project:

1. **Proof of control of the seller address.** A wallet session has no server identity today: the scope cookie is a filter the browser sets. Writing or listing a seller's drafts on the server needs proof. Proposed: the server issues a short-lived challenge; the wallet signs a typed message naming the portal's origin, the address, the chain and the challenge; the server verifies it and sets an HttpOnly cookie signed with a server secret, valid for a few hours and for that address only. An account session cannot sign in the browser today, so it would keep browser storage until that is solved.
2. **Server routes** under the portal's API, behind the same-origin check and the load limits already there: list and read a seller's offers, save a draft, activate with a signature that the server verifies again, withdraw, delete a draft. Reads of a signed offer by id need no proof: a signed offer is public.
3. **A store for the Domain pages** that implements the existing store interface over those routes, with browser storage kept as the fallback when no project is configured.
4. **Short links.** With a server store the card and the checkout can take an offer id instead of the whole signed offer in the link, and a withdrawn offer can be refused. The long link keeps working and cannot be withdrawn; the pages should say which kind a seller is copying.
5. **Configuration.** The project URL and its secret key as server-only variables. The secret key must never reach the browser bundle, the logs or the repository.

## Open questions for the owner

- Whether offers already saved in a browser should be offered for upload when the store is switched on.
- Whether withdrawal should also refuse the long, self-contained links that are already in circulation (it can, at this portal's checkout, by looking the id up; other copies of the terms cannot be recalled).
