# What sinera-app provides for a developer portal

Survey of `Archiver-KA/sinera-app` at commit `1ace75c` (2026-11-12), read from code, migrations and its backend documents. It answers one question: what can a separate developer-facing web app rely on today? Paths are relative to that repository; `S` is `supabase/functions/server`, `M` is `supabase/migrations`.

Not verified: the deployed database and the live services. Migrations and route code were read, not exercised.

## Summary

- CAEM in sinera-app is an **off-chain commercial planning and record layer, not an ATP chain indexer**.
- Every read and write route is bound to the signed-in Sinera user. Nothing is keyed by an arbitrary wallet address or by a third-party developer credential.
- `/v1` accepts only a Privy access token. There is no sign-in-with-wallet for `/v1`.
- API keys exist but reach almost nothing: personal keys read three identity routes; organization keys are issued and then refused everywhere.
- Everything ATP-related is pinned to BSC Testnet (chain id 97). There is no mainnet and no Solana ATP path.

## Identity

| Topic | Finding | Where |
| --- | --- | --- |
| Account | `application_users` with one or more `application_identities` (provider `privy`, subject = Privy DID). Each account gets a personal organization; roles owner / admin / member | `M/20260901000001`, `M/20260901000002`, `M/20261024230230` |
| Auth on `/v1` | Privy ES256 access token verified offline, then principal, account state, cell routing | `S/sinera-privy-auth.ts:178-215`, `S/sinera-v1.ts:551-680` |
| Sign-in methods | Email, Google, passkey. No external-wallet login in the web app | `Frontend/sinera-web/src/features/auth/live-privy-config.ts:13-19` |
| Password auth | Supabase Auth is only a password/OTP store behind `/v1/auth/password/*`, which mints a JWT Privy Custom Auth accepts. Signup and change are retired (410) | `S/sinera-password-auth-routes.ts`, `S/sinera-password-tokens.ts` |
| Service principals | Four fixed internal principals; never an external developer identity; not wired into `/v1` | `S/sinera-service-principal.ts`, `packages/principal/src/principals.ts` |

## Wallets

- `application_wallets` holds wallets linked through Privy. A wallet "is never a login principal and never a selected Root" (`M/20260901000003`).
- `GET /v1/me/wallets` lists them; `POST /v1/me/wallets/reconcile` links wallets from a Privy identity token (`S/sinera-v1.ts:1930-2060`). Root selection is `GET/PUT/DELETE /v1/me/root`.
- Sign-in with a wallet exists only in the legacy claim bridge (`S/wallet-auth-claim-bridge.tsx`). Its token is accepted only by legacy handlers, not by `/v1`; it depends on tables the active migrations do not create; the plan marks it for retirement.
- Solana appears only as a namespace type. No Solana ownership proof or sign-in.

## API keys and machine credentials

| Kind | Format | Issued by | Accepted by |
| --- | --- | --- | --- |
| Personal key | `snr_api_` + 64 hex | `GET/POST/DELETE /v1/me/api-keys` (Privy session; at most 10 active; expiry 7, 30, 90 or 365 days) | `GET /v1/api/{profile,wallets,preferences}` only |
| Organization key | `snr_org_` + 64 hex | `/v1/organizations/:id/credentials` | Nothing: refused with `organization_credential_unsupported` on reads and `credential_cannot_command` on commands |
| Delegation token | `snr_dt_` + 64 hex | `POST /v1/me/delegations` (TTL at most 24 h) | Organization context, usage, billing and change-feed reads |
| Storefront public key | `snr_pk_` + 32 hex | `/v1/organizations/:id/storefront-keys` | No mounted storefront route found |

Secrets are returned once and stored as prefix plus SHA-256. There are no webhook secrets, OAuth clients, developer-app registry routes or outbound webhooks (webhooks are specified for a later phase only).

## HTTP surface

- Entry point: Edge function `v1`; real URL `https://<project>.supabase.co/functions/v1/v1/...`. The Supabase anon key is not needed.
- Error envelope `{ error: { code, message, requestId }, details?, retryable?, retryAfterSeconds? }` (`packages/contracts/src/errors.ts`). Request id header `X-Sinera-Request-Id`.
- Idempotency through the `Idempotency-Key` header on most commands; personal key creation uses `clientRequestId` in the body.
- CORS: fixed first-party origins plus `SINERA_CORS_ALLOWED_ORIGINS`; localhost allowed outside production mode (`S/edge-app.ts:5-109`). A new origin needs an environment change on the Edge function and an allowed origin in the Privy app.
- No OpenAPI document. `packages/contracts` types cover `me`, errors, feed and idempotency only.

## CAEM and the commit modules

| Module | Role |
| --- | --- |
| `S/sinera-caem-record.ts` | Validates shared CAEM records; persists nothing; `authorityEffect = NONE` |
| `S/sinera-commit-templates.ts` | Code-shipped plan templates |
| `S/sinera-contract-plan-*` | Plan engine: immutable source, draft, event ledger, validate, approve |
| `S/sinera-commit-offers.ts`, `-listings.ts`, `-runs.ts` | Seller offers a plan to a buyer; marketplace listings; repeating commits |
| `S/sinera-commerce-execution-*` | Builds and reconciles `createAndEscrow` for a payment request |

Pipeline: seller creates and approves a plan → offer or listing → buyer accepts (application-level only) → execution proposal → both parties approve the artifact → the browser's Privy wallet sends the allowance and `createAndEscrow` → `reconcile` reads the chain and stores the Atom id and attempt evidence.

It is not an indexer:

- Nothing scans ATP 2.4 events. The only `eth_getLogs` is legacy code for the superseded protocol. The `sinera_indexer` role exists; the backend plan lists "ATP indexer/keeper" as not started.
- On-chain data reaches the database only on user action: `atom_id`, `tx_hash` and finality evidence on executions (`M/20261008121124`), and `session_id` on registered delegate policies (`M/20261012091518`).
- Not stored: dispute trace, delegation consumption and revocation, fee claims, post-escrow lifecycle. These are read live when a party opens their own order.
- No route takes an Atom id or wallet address and returns data about it. `GET /v1/me/orders` returns only the caller's executions that are confirmed or settled.

## ATP integration in the app

- The server compiles the exact intent with hand-written ABIs and EIP-712 (`S/sinera-commerce-execution-compiler.ts`). It does not use `@sinera/atp-sdk`.
- Direct path: the user's Root wallet (Privy embedded) signs and sends from the browser; the server cannot broadcast. Limited to Root-direct, seller-acceptance mode.
- Agent path: `services/sinera-agent-signer` sends `executeCreate` and `acceptOriginalWithSession` through Privy server wallets under EIP-7702, behind `SINERA_AGENT_EXECUTION_ENABLED` and an account allowlist.
- Delegation: `POST /v1/me/delegate-policies/prepare` returns the unsigned `createSession` transaction; the wallet sends it; `…/register` verifies it on chain and stores the session.
- Deployment data is hard-coded in `S/sinera-atp-deployment.ts` (2026-09-20 and 2026-10-08, chain id 97) and chain id 97 is enforced by database constraints and the frontend.
- The create path is tied to Sinera commerce: account, Root wallet, plan template, `@handle` counterparty. It is not a generic integration API.

## What a developer portal can and cannot rely on

| Need | Backend support |
| --- | --- |
| Sign in, read account and linked wallets | Yes, with a Privy session and the origin allowlisted |
| Manage personal API keys | Yes |
| List my Atoms | Partly: only Atoms created through the app and confirmed or settled |
| Atom by id or by wallet; Atoms created outside the app | No |
| Dispute trace, delegation consumption, fee claims | No stored data |
| Create an Atom or a session generically | No: the existing path is commerce-specific |
| Developer machine credentials on ATP endpoints, webhooks | No |
| Mainnet, Solana | No |

Consequence for the portal: read the chain directly and scope by address; prepare and simulate writes with the SDK and let the developer's wallet sign; use sinera-app for the account, its wallets, API keys and the app's own records.
