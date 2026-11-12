# ATP Developer Portal — internal security review, 12 November 2026

Status: **2 CONFIRMED FINDINGS (2 Low), 13 REJECTED CANDIDATES, NO CRITICAL/HIGH/MEDIUM** in the
part reviewed so far. Details: [FINDINGS.md](FINDINGS.md) · sweep and rejections:
[CLASS_REVIEW.md](CLASS_REVIEW.md) · reproduction scripts: [poc/](poc/).

| ID | Severity | Summary | Disposition |
|---|---|---|---|
| PR-01 | Low | The open API routes each cost dozens of upstream RPC calls and had no limit | Fixed at `50a9a20` |
| PR-02 | Low | A transaction prepared from earlier terms could be sent after the terms were edited | Open: the fix follows the rebuild of the creation flow in progress |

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

**Not in this pass:** the Domain section (`src/lib/caem/**`, `src/app/(dashboard)/domains/**`,
`src/app/embed/**`, the offer part of the Create Atom flow). It was being rebuilt during the
review and gets its own pass; this page is updated when that is done.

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

## Not checked

Real wallet behaviour; the live account service and its sign-in provider; the Atom flow past a
successful simulation with a wallet-signed intent (no funded key); upstream RPC throttling; the
Domain section.
