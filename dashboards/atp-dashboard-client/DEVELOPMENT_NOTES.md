# ATP Developer Portal: development notes

Notes for people changing the developer portal (`Archiver-KA/ATP-Dashboard-Client`). The repository's own README covers running and configuring it; its `docs/guides/` cover using it.

## Identity code map

| Path | What |
| --- | --- |
| `src/lib/wallet/`, `src/components/wallet/wallet-provider.tsx` | Wallet discovery (EIP-6963, `window.ethereum` fallback), connection, `accountsChanged` / `chainChanged` / disconnect, silent reconnect, switch or add network (`useWallet()`) |
| `src/lib/sinera/`, `src/components/sinera/` | Typed `/v1` client, the Privy runtime (loaded only when configured), `useSinera()`, `useSineraAppData()` |
| `src/components/session/session-provider.tsx` | `useSession()` → `{ kind: "none" \| "wallet" \| "sinera", scope, wallets, getSigner, … }`. Starting one kind ends the other |
| `src/components/session/session-actions.ts` | Server Action that sets or clears the `atp-scope` and `atp-session` cookies together |
| `src/lib/atp/scope.ts`, `current-scope.ts`, `src/lib/session/server.ts` | Scope parsing and the server-side readers |
| `src/lib/atp/write/`, `src/app/api/atp/` | Server-side preparation and simulation of creations and sessions; the HTTP API the wizards call |

The scope is a filter over public chain data, not access control. The payer or root of a prepared write must be in the scope: that is a consistency check for the UI. The wallet signature is what authorises.

## Sinera `/v1` routes the portal calls

| Client function | Route |
| --- | --- |
| `getMe`, `createAccount` | `GET /v1/me`, `POST /v1/me` |
| `listWallets`, `reconcileWallets` | `GET /v1/me/wallets`, `POST /v1/me/wallets/reconcile` (`Idempotency-Key` header, body `{ identityToken }`) |
| `listApiKeys`, `createApiKey`, `revokeApiKey` | `GET/POST/DELETE /v1/me/api-keys` (idempotency through `clientRequestId` in the body) |
| `listOrders` | `GET /v1/me/orders` |
| `listDelegatePolicies` | `GET /v1/me/delegate-policies` (no `result` wrapper, unlike the others) |

Every call sends the bearer token and `X-Sinera-Request-Id`, times out at 25 s and decodes the error envelope.

## Prerequisites on the Sinera side

1. The portal's origin on the `/v1` CORS allowlist (`SINERA_CORS_ALLOWED_ORIGINS`; localhost is allowed outside production mode).
2. The same origin in the Privy app's allowed origins.
3. The Privy app returns identity tokens (needed by wallet reconciliation).

## What has and has not run against real services

| Area | Status |
| --- | --- |
| Chain reads, scoped queries, write preparation and simulation | Verified against BSC Testnet. `scripts/verify-write.mjs` reproduces the calldata of all 28 recorded creations and 3 recorded sessions byte for byte |
| Wallet session | Verified in a browser with a mock injected wallet. No transaction was ever broadcast |
| Sinera account session | Run only against the local stand-in API. Never run against Privy or the real `/v1` |
| Signing in an account session (Privy embedded wallet) | Written from Privy's documentation; unverified |
| Orders and delegate-policy shapes | Taken from route and migration code, not from a live response |
| Creation while paused; a reverted transaction | Not reachable on the current chain; tested only with fabricated responses |
| Create Atom and Create session wizards | Verified in a browser with a mock injected wallet that never broadcasts. A send was imitated by returning the hash of a recorded transaction, which also exercises the id-mismatch error |
| A mined token approval; a wallet-signed creation reaching a successful simulation | Not run: no funded key was available. The simulation-success path was run only with the recorded buyer as sender, which needs no signature |
| Live disputes, the attention list, "From the Sinera app" records | Seen only with example or stand-in data; the developer addresses used had none on the chain |
| Final state (2026-11-12) | `tsc`, `eslint`, `next build` in both ledger modes, `verify-chain.mjs` and `verify-write.mjs` (133 checks) pass on the branch tip |

## Branch history

The branch `claude/lucid-davinci-9dwc6p` of `ATP-Dashboard-Client` was rebuilt on 2026-11-12 as nine commits from the final tree, so that no commit carries the working documents now kept in this folder. The tree at the tip is unchanged by the rebuild; intermediate commits were not built individually.

## The local stand-in API

`scripts/dev/sinera-stub.mjs` stands in for the `/v1` routes during development. It is not the real service. It mirrors this code in `sinera-app` (`supabase/functions/server/`):

```text

  sinera-v1.ts:720-739        GET  /v1/me                 four legacy keys + six identity keys
  sinera-v1.ts:764-1006       POST /v1/me                 first-login account creation
  sinera-v1.ts:551-680        authentication outcomes     401 UNAUTHENTICATED (+ details.reason session_revoked),
                                                          403 FORBIDDEN_ACCOUNT_NOT_PROVISIONED, 403 FORBIDDEN account_*
  sinera-v1.ts:1930-1957      GET  /v1/me/wallets         WalletView list (sinera-wallet-reconciliation.ts:258-288)
  sinera-v1.ts:1970-2171      POST /v1/me/wallets/reconcile   Idempotency-Key required, body { identityToken }
  sinera-account-settings-routes.ts:70-140
                              GET/POST/DELETE /v1/me/api-keys   clientRequestId UUID in the body, name <= 80,
                              1-3 scopes from the allowed three, expiresInDays in 7/30/90/365, limit 10 active
                              (migration 20260918045004_..._ai_rules.sql:56), secret `snr_api_` + 64 hex returned once (201)
  sinera-commerce-execution-routes.ts:192-199   GET /v1/me/orders   { requestId, result: { outcome, items, nextCursor, counts } }
                              (items per migrations/20261111000100_commerce_request_delivery_address.sql:346-405,
                               execution per 20261008121124_commerce_execution_ledger.sql:135-143)
  sinera-delegate-routes.ts:183-186             GET /v1/me/delegate-policies   { wallets, policies, bindings, unavailable... }
  sinera-errors.ts:176-201,280-300              error envelope { error: { code, message, requestId }, details?, retryable?, retryAfterSeconds? }
  edge-app.ts:26-32           CORS allowed/exposed headers
  sinera-request-context.ts:44-58               X-Sinera-Request-Id: 8-100 chars [A-Za-z0-9._:-], echoed back

What it does NOT check: Privy token signatures (the token is just a name that picks a fixture),
identity-token validity, cell routing, rate limits, idempotent replay of reconcile responses.

Tokens (the Bearer value) pick the fixture:
  stub-ada       provisioned account with 2 EVM wallets (one current Root), 1 Solana wallet, 3 orders, 2 delegation sessions, 2 keys
  stub-limit     provisioned; holds 9 active keys, so the 10th is allowed and the 11th is refused (409 api_key_limit_reached)
  new-user       no account yet: 403 FORBIDDEN_ACCOUNT_NOT_PROVISIONED until POST /v1/me
  expired        401 UNAUTHENTICATED
```
