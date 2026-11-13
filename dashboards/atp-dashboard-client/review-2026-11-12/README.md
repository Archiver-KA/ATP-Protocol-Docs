# ATP Developer Portal — internal security review, 12 November 2026

Status: **5 CONFIRMED FINDINGS (5 Low), 23 REJECTED CANDIDATES, NO CRITICAL/HIGH/MEDIUM.**
Two passes: the core at `a65fa47` and the Domain section at `92601ca`. Details:
[FINDINGS.md](FINDINGS.md) · sweep and rejections: [CLASS_REVIEW.md](CLASS_REVIEW.md) ·
reproduction scripts: [poc/](poc/) (core), [poc-domain/](poc-domain/) (Domain).

| ID | Severity | Summary | Disposition |
|---|---|---|---|
| PR-01 | Low | The open API routes each cost dozens of upstream RPC calls and had no limit | Fixed at `50a9a20` |
| PR-02 | Low | A transaction prepared from earlier terms could be sent after the terms were edited | Fixed at `79f61ba` |
| PD-01 | Low | A stored draft with a malformed form crashed the Drafts tab and the offer page, with no way to delete it | Fixed at `6761564` |
| PD-02 | Low | A card showed a verified offer with a pay button that the checkout could never prepare, when a reference had spaces around it | Fixed at `6761564` |
| PD-03 | Low | Each request for a card with a made-up signature cost the server two or three upstream calls, uncached and unlimited; the coded timeouts did not hold | Fixed at `6761564` |

This is an internal engineering review in the manner of the protocol's own
[bug hunt of 6 November](../../../audit/bughunter-2026-11-06/README.md). It is not an
independent audit, it closes no gate, and absence of a finding is not proof of absence of
vulnerabilities. The application runs only on development machines; the chain data it shows is
public.

## Scope

`Archiver-KA/ATP-Dashboard-Client` at commit `a65fa47`:

- the server routes `src/app/api/atp/**` and the write layer `src/lib/atp/write/**`;
- network, scope, session and send-switch code under `src/lib/atp`, `src/lib/session`,
  `src/components/session`;
- `src/proxy.ts`, `next.config.ts`, both server actions;
- the browser's transaction path `src/components/write/**` and the two creation wizards;
- wallet and account code (`src/lib/wallet`, `src/lib/sinera`, `src/components/{wallet,sinera}`);
- the development stand-in for the account API, the vendored tarballs, `pnpm audit --prod`.

**Second pass, at `92601ca`:** the Domain section: `src/lib/caem/**` (templates, the offer
format and its typed data, the link codec, server verification, browser storage),
`src/app/(dashboard)/domains/**`, the public card `src/app/embed/offer/**`, and the checkout
from an offer in the Create Atom flow. A second reviewer, working from a build of that commit in
a separate directory.

## Method

One reviewer, working from the code and a production build, with no knowledge of how the
application was built beyond its claims. Fourteen classes were swept one by one
([CLASS_REVIEW.md](CLASS_REVIEW.md)). A candidate became a finding only if it had a concrete
step-by-step path, a root cause in the repository, no reliance on a privilege the application
already trusts, and a reproduction that was run. Candidates that failed a test are listed as
rejected, not dropped. Hardening items that are not vulnerabilities are listed as
observations with their disposition.

The reproductions ran against a production build served locally, with the send switch off and
on, a browser driven by Playwright with an injected wallet that captures `eth_sendTransaction`
and never forwards it, and a local counting proxy in front of the public RPC. **No transaction
was broadcast.**

## Claims tested

| # | Claim | Result |
|---|---|---|
| 1 | The server never holds a key, never signs, never broadcasts | Held |
| 2 | Nothing is sent without a successful simulation of that exact call; the wallet is asked for exactly the prepared transaction | Held in part: see PR-02 and the calldata observation |
| 3 | With `ATP_SEND_NETWORKS` unset no code path asks a wallet to send | Held |
| 4 | Token approval is for the exact amount | Held |
| 5 | The scope cookie only filters what is shown | Held |
| 6 | Every route except the embed card refuses framing | Held (the exemption was wider than the one path; tightened) |
| 7 | The development stand-in cannot be enabled in production or against a non-loopback address | Held |
| 8 | No secret reaches the browser bundle or the logs | Held |

## Claims tested, Domain section

| # | Claim | Result |
|---|---|---|
| 1 | A pay button shows only for an offer whose signature verifies, on a deployed network, in an admitted stablecoin, not expired, within the template's rules | Held, with PD-02 as a case where the card accepted what the checkout refused |
| 2 | Nothing in a link changes what is paid, to whom or under which rules without breaking the signature; the checkout's request equals the offer's | Held: the captured request equalled the offer's terms; any drift is blocked |
| 3 | The card uses no cookie, session or token; offer text cannot inject markup, scripts, styles or links | Held |
| 4 | Only the card can be framed | Held |
| 5 | Corrupt, hostile or old stored records cannot crash the pages or count as verified | Not held for a malformed draft form: PD-01 |
| 6 | An offer signature cannot be used for another chain, network or format version | Held |

## Not checked

Real wallet behaviour; the live account service and its sign-in provider; the Atom flow past a
successful simulation with a wallet-signed intent (no funded key); upstream RPC throttling; a
real hostile contract wallet (simulated with a stub RPC); the path with sending switched on.

## Fixes and their verification

The fixes were made by the supervisor and a builder, not by the reviewers. After the last fix
(`79f61ba`, then `44a767e`) the application's own checks pass (type-check, lint, both builds,
`verify-chain`, `verify-write`, `verify-offer`, `verify-send-switch`, `verify-send-integrity`,
`verify-sdk-enums`), and the reviewers' reproductions were re-run against a production build of
the fixed code:

| Finding | Before | After the fix |
|---|---|---|
| PR-01 | 20 parallel preparations all answered 200, 556 upstream calls | 8 answered 200 and 12 answered 429; the next single request was answered |
| PR-02 | Forward after an edit reached Send; the wallet was asked to send the earlier transaction | Forward stays on Terms, no Send step, no send request ([poc/pw-stale.cjs](poc/pw-stale.cjs) cannot find the button and times out) |
| PD-01 | Drafts tab and offer page failed to load | Both render; the malformed record is ignored ([poc-domain/pw5.cjs](poc-domain/pw5.cjs)) |
| PD-02 | Verified card with a pay button for an offer the checkout refused | The card is "not available" with the reason, no button; a clean control offer still shows its button ([poc-domain/recheck-pd02.mjs](poc-domain/recheck-pd02.mjs)). The same for a title with a text-reordering character and an item title with a zero-width character |
| PD-03 | Made-up signature, account seller: a block read and a code read. Stalled seller contract: 25 s, called three times | One code read. Stalled contract: answered after 6.0 s, called once ([poc-domain/t2.mjs](poc-domain/t2.mjs)) |

Also re-checked: a body that is not UTF-8 answers 400; `/embed/offers` and `/embed/offer/x`
carry the refuse-framing headers and `/embed/offer` alone may be framed; pages carry `nosniff`,
a referrer policy and a permissions policy.

Open after this review:

- A contract-wallet check that times out is reported as "did not approve" and remembered for 20
  seconds; it should be "could not be asked" and not remembered.
- The stored list marks a record active on the presence of a signature without checking it.
- No script content-security policy; no HSTS (hosting layer).
- 11 transitive dependency advisories remain (6 high, 5 moderate) in `ws`, `zod`,
  `decode-uri-component` and `uuid`, reached through the sign-in SDK and its wallet connectors.
- Deployment verification is repeated on every API request; the card route has no per-client
  budget of its own.
- The re-runs were done by the supervisor with the reviewers' scripts, not by the reviewers.

## Follow-up of 13 November

The review of the explorer ([../../atp-dashboard/review-2026-11-13/](../../atp-dashboard/review-2026-11-13/README.md))
found two faults that this portal had in the same form: the API limiter took the client address
from the first `X-Forwarded-For` entry, which a caller controls (its EX-04), and the portal's
errors kept the RPC client's error, which carries the endpoint URL, as their cause (its EX-06).
Both were fixed at `c1608a7`; the re-test is recorded there.

What changes for PR-01: the per-client budget now exists only for a request whose address is
known, which needs `ATP_TRUSTED_PROXY_HOPS` to be set by an operator behind a reverse proxy.
With the default (no trusted proxy) the bounds are the shared budget and the cap on requests at
once; the cap is what produced the 8 answers and 12 refusals above and is unchanged.
