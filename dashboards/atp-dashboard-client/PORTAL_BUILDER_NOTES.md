# Portal builder notes

Rules for building pages of the ATP Developer Portal. Read with `docs/CLIENT_PORTAL_PLAN.md` (what the product is and why) and `docs/PAGE_BUILDER_GUIDE.md` (design-system rules, which still apply except where this file says otherwise).

## What differs from the internal dashboard

- The portal is **not read-only**: it creates Atoms and delegation sessions. Those two flows are the only writes. Every other page shows data; do not add other protocol actions.
- Everything is about **the developer's own records**. The data layer already filters by the session's scope and marks the developer's role on each record (`roles` on Atoms, `myRole` on sessions). Never widen a list to the whole protocol.
- No release gates, audit findings, conformance rows or authority warnings anywhere.

## Sessions

`useSession()` from `@/components/session/session-provider` gives `{ kind: "none" | "wallet" | "sinera", scope, wallets, getSigner, ... }`. On the server, `currentScope()` from `@/lib/atp/current-scope` and `currentSessionKind()` from `@/lib/session/server`.

- **Wallet session:** one connected address; only its on-chain data. No Sinera app data.
- **Sinera account session:** the wallets come from the Sinera app; `useSineraAppData()` from `@/components/sinera/sinera-provider` gives the app's own records (`orders`, `delegatePolicies`). Show app records only in this session, and label them "From the Sinera app": they are not read from the chain.
- The two are never merged. Do not read a browser wallet in an account session.
- Signed-out ledger pages are already replaced by the connect prompt (`session-gate`). Pages that stay open to everyone (Atom detail, lookup, network) must work with an empty scope.
- The scope is a filter, not access control. Signing is what proves control of an address.

## Data

- Read data only through `@/lib/atp` on the server; client components import pure helpers from `@/lib/atp/format`, `/types`, `/enums`, `/scope`, never the index (it would pull the ledger into the browser bundle).
- Writes go through the HTTP API documented in `src/lib/atp/write/README.md`. Do not call the SDK or viem contract writes from the browser except to send the exact unsigned transaction the API returned.
- Clock and provenance come from the snapshot (`useNow()`, `useSnapshot()`, `SampleDataBadge`), as in the guide.

## Write safety (binding for the two wizards)

1. The server prepares and simulates; the wallet signs and sends. No key ever reaches the portal.
2. Nothing is sent without a successful simulation of that exact call, shown to the user with the decoded preview (who pays what, fees, deadlines, what a delegate may do).
3. The user sees the network, the contract address and the function before signing. Wrong network blocks sending.
4. A failed simulation shows the decoded reason and how to fix it; it never offers "send anyway".
5. After sending, read the outcome from the chain (`GET /api/atp/transaction/[hash]`) and compare it with what was prepared (predicted Atom id / session id). A mismatch is shown as an error, not a success.
6. ERC-20 approval is its own explicit step with the exact amount; never request an unlimited allowance.
7. Confirmation copy states plainly that the action moves real tokens on the named network and cannot be undone.

## Testing without real funds or real sends

Nothing in development or tests may broadcast a transaction.

- **Mock wallet:** in Playwright, inject an EIP-1193 provider announced over EIP-6963 with `addInitScript` (see the identity engineer's approach in their test notes in `README.md`). Its `eth_sendTransaction` must never forward anything to a network.
- **A funded identity for simulations:** the address `0xB43F3f31fae56C4e8C0be36EC6f84dD5B1571c14` (the buyer of the recorded 2026-10-08 live run) holds test tokens and allowance on BSC Testnet, and `0x282Be18838D7079C215F49749a9606d77e00888b` is the recorded seller. A mock wallet that reports the buyer's address can prepare and simulate a creation successfully without any signature when the payer is the buyer and acceptance mode is SELLER. It cannot sign (nobody here has its key), so flows that need the buyer's signature are tested with a throwaway key as the root instead, where simulation is expected to fail for lack of funds.
- **Pretending a send happened:** have the mock wallet's `eth_sendTransaction` return the hash of a recorded transaction (creations and `createSession` calls are in `/home/user/ATP-Protocol-Docs/deployments/bsc-testnet-20261008/live-results.json`). The outcome reader then reads that real, finalized transaction. Its Atom id will differ from the one just prepared, which exercises rule 5.
- **Account session:** the shared dev server runs with the local Sinera stub (`scripts/dev/sinera-stub.mjs`, token `stub-ada`). The stub's wallets have no chain data. It is a stand-in, not the real service; say so in anything you report.

## Shared dev server

One dev server is already running on `http://localhost:3000` in chain mode (real BSC Testnet reads) with the Sinera stub on `http://127.0.0.1:4010`. Do not start, stop or restart either, do not run `next build`, and do not change `package.json`. `scripts/screenshot.mjs` writes to the git-ignored `docs/handoff/`; states that need a session need a short throwaway Playwright script (Playwright is installed globally: `require` it from `npm root -g`).

## Ownership

You own only the folders named in your brief. Shared code (`src/components/{atp,shell,session,wallet,sinera,ui,reui}/**`, `src/lib/**`, `src/app/(dashboard)/layout.tsx`, `src/app/api/**`) is not yours: if it lacks something, work around it locally and report it. Run no git command that writes.
