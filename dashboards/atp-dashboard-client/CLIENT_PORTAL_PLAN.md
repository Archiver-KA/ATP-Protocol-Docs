# ATP Developer Portal: plan and verified constraints

This repository is the **client developer portal** for the ATP Protocol 2.4.0: the dashboard for developers who build payment systems on ATP. It started as a copy of the internal operations dashboard (`Archiver-KA/ATP-Dashboard`, commit `96aaca6`) and shares its shell, design system and chain data layer.

The internal dashboard shows the whole protocol to the protocol team. The portal shows **one developer their own integration**, and lets them **create Atoms and delegation sessions**.

## Product decisions (from the product owner)

1. There are **two kinds of user, kept separate**: a user who signs in with a **wallet** and has no Sinera account (sees only that wallet's on-chain data), and a user who signs in with a **Sinera app account** (wallets are taken from the Sinera app, and only then is Sinera app data available). Account API in `Archiver-KA/sinera-app`.
2. The portal is **read and write**: it creates Atoms and delegation sessions.
3. Networks: BSC Testnet now; the design must be ready for **mainnet on both EVM and Solana**.

## What exists today (verified in code, 2026-11-12)

### Chain

- One usable ATP 2.4 deployment: BSC Testnet (chain id 97), 2026-10-08. No mainnet deployment and no Solana deployment exist. The release record blocks production promotion.
- The TypeScript SDK `@sinera/atp-sdk` 0.1.0 (vendored in `vendor/`) prepares, simulates, writes and reads back transactions: `prepareCreation`, `prepareSession`, `approvalCall`, `simulate`, `write`, `waitAndReadback`.

### sinera-app backend (`/v1` Edge API)

- **CAEM is not an indexer.** It is an off-chain commercial planning layer (plans, offers, listings, commit runs) with no chain authority. Nothing in sinera-app scans ATP events; the `sinera_indexer` role exists but the indexer is not started. On-chain data reaches the database only when a signed-in user acts on their own order (atom id, tx hash, finality evidence) or registers a session.
- There is **no lookup by atom id or by wallet**, and no stored dispute trace, delegation consumption, fee claims or post-escrow history.
- Its create-Atom path is tied to Sinera commerce (account, Root wallet, plan template, `@handle` counterparty). It is not a generic integration API and does not use the SDK.
- **Auth:** `/v1` accepts only a Privy access token (login methods: email, Google, passkey). There is no sign-in-with-wallet for `/v1`; the legacy wallet bridge issues a token `/v1` rejects.
- **Wallets:** `GET /v1/me/wallets` lists wallets Privy has linked to the account; `POST /v1/me/wallets/reconcile` links them from a Privy identity token.
- **API keys:** `GET/POST/DELETE /v1/me/api-keys` manage personal keys (`snr_api_…`, shown once, at most 10, expiry 7/30/90/365 days). Today a key can only read `GET /v1/api/{profile,wallets,preferences}`. Organization keys can be issued but every route refuses them. There are no webhooks and no key-authenticated ATP endpoints.
- **Calling it from this app** needs: the API base URL, the Privy app id, this app's origin added to `SINERA_CORS_ALLOWED_ORIGINS` and to the Privy app's allowed origins. Localhost is allowed outside production mode.
- Everything in sinera-app is pinned to chain id 97.

## Architecture that follows

| Concern | Decision |
| --- | --- |
| Ledger data | Read the chain directly with the existing data layer (`src/lib/atp`), scoped to the developer's addresses. No dependency on CAEM. An indexer can replace the in-process scan later behind the same adapter interface; it will be needed at mainnet volume. |
| Two kinds of session | A developer is in exactly one of two sessions at a time; they are never merged. Signing in one way ends the other. |
| 1. Wallet session | Connect an injected wallet (EIP-1193, discovered through EIP-6963). No Sinera account is involved. The portal shows only what the chain holds for **that one address**, and that wallet signs transactions. No Sinera app data, no API key management. |
| 2. Sinera account session | Sign in to the Sinera account (Privy). The wallets come **from the Sinera app** (`GET /v1/me/wallets`), not from a connected wallet, and they define what is shown. Only this session shows data that lives in the Sinera app (orders, registered delegation sessions, API keys). Enabled only when `NEXT_PUBLIC_PRIVY_APP_ID` and `NEXT_PUBLIC_SINERA_API_BASE_URL` are set. |
| Scope | The set of addresses the current session means: the single connected address (wallet session) or the account's wallets from the Sinera app (account session). Stored in the `atp-scope` cookie so server components can filter; the session kind is stored beside it. Chain data is public, so the scope is a filter, not access control. |
| Writes | Server prepares and simulates with the SDK and returns the exact unsigned call plus a decoded preview. The browser wallet signs and sends. The server never holds a key and never broadcasts. Every write is simulated first; a failed simulation blocks sending and shows the decoded reason. |
| Networks | Registry of networks with a status each: BSC Testnet (deployed), BSC Mainnet (not deployed), Solana (not deployed). Writes are only offered on a deployed network. Adding a mainnet is a deployment record plus configuration, not code. |
| Internal material | Release gates, audit findings, the conformance matrix and authority-wallet warnings are **not** shown in the portal. A public "Network" page shows contract addresses, tokens and fees. |

## Pages

| Route | Purpose |
| --- | --- |
| `/` | Home: my Atoms by state, what needs my attention, my recent activity, network status. Signed-out: connect prompt. |
| `/atoms`, `/atoms/[id]` | My Atoms (role per row: buyer, seller, payer). Detail with tabs as in the internal dashboard. Any Atom can be opened by id for debugging. |
| `/atoms/new` | Create Atom: terms, policies, preview, simulate, sign and send, read back. |
| `/delegations`, `/delegations/new` | Sessions where I am root or delegate; create a session. |
| `/disputes` | Cases on my Atoms (read-only). |
| `/developers/keys` | Sinera API keys. Account session only; a wallet session sees why it is unavailable. States plainly what a key can call today. |
| `/developers/network` | Contract addresses, tokens, fee rates, RPC and SDK quickstart for the selected network. |
| `/developers/lookup` | Find an Atom, session or transaction by id or hash. |
| `/account` | The current session: the connected wallet, or the Sinera account with the wallets the app returned. How to switch to the other kind of session. |

## Out of scope for the first version

- Acting on existing Atoms (accept, complete, cancel, open dispute, sign consensus), revoking sessions, claiming fees or receipts.
- Webhooks, organization keys, key-authenticated ATP endpoints: these do not exist in sinera-app.
- Solana and mainnet data sources: the slots exist; the deployments do not.
- An indexer.

## Needed from the Sinera side to go live

- The Privy app id and the `/v1` base URL for each environment.
- This portal's origin on the `/v1` CORS allowlist and in the Privy app's allowed origins.
- A decision on whether personal API keys should gain ATP scopes, and whether organization keys will be accepted.
- Mainnet and Solana deployment records when they exist.
