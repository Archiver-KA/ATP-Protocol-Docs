# Dashboard status — 12 November 2026

Non-normative. The [developer portal page](README.md) and the
[platform plan](ATP_UNIFIED_DEVELOPER_PLATFORM_PLAN_VI.md) of 11 November describe the Network
Explorer, the Interactive Playground and the Developer Dashboard as specified or planned only,
with no application. That was accurate when they were written. This page records what has been
built since; it does not change the release verdict, any gate owned by the
[release gates document](../ATP_RELEASE_SECURITY_GATES.md), or the status of gates (a) to (d)
of the plan. Earlier pages are left as written.

## What exists

| Application | Repository | State | For |
| --- | --- | --- | --- |
| ATP Dashboard | `Archiver-KA/ATP-Dashboard` | Pull request #1 open against `main`, not merged | The protocol team: a read-only view of Atoms, disputes, delegation sessions, settlement, assets, configuration and the release record |
| ATP Developer Portal | `Archiver-KA/ATP-Dashboard-Client` | Branch `claude/lucid-davinci-9dwc6p`, no pull request | Developers building on ATP: their own records, preparing Atoms and delegation sessions, commercial templates with signed offers, the network reference and lookup |

Neither application is deployed anywhere. Both were run only on development machines.

Both read the 2026-10-08 BSC Testnet deployment record through the EVM SDK built from
ATP-Protocol `ac22f16`. Both list Solana as not deployed and read nothing from Solana; the
Solana SDK built from ATP-Protocol-Solana `3d778b4` is kept beside them for a later adapter.
Working records are under [`dashboards/`](../../dashboards/README.md).

## How the applications relate to the plan's surfaces

| Surface in the plan | What was built | Differences from the plan |
| --- | --- | --- |
| Network Explorer (section 4) | Both applications verify the recorded deployment and read Atoms. The portal's Lookup takes an Atom id, a session id, a transaction hash or an address | The deployment is the recorded one, not one the user supplies. Lookup takes bare ids, not the locator strings of section 3.3. The dashboards also scan events to list records, which section 4 puts out of scope for v1 |
| Interactive Playground (section 5) | The portal prepares and simulates `createAndEscrow` and `createSession`, shows the decoded call and the typed data, and exports the prepared transaction as JSON | The portal also asks the connected wallet to sign typed data (Atom intent signatures, and a portal-level signature over an offer). Section 5 has no signing path in v1. See the decision below |
| Developer Dashboard (section 6) | The portal has accounts in two forms (a connected wallet, or a Sinera account whose API keys it lists and creates), and the commercial-template section | Built before the four gates passed and without the separate product requirements document section 6 asks for. No analytics and no billing |
| Unified access layer (section 3) | Not built. Each application has a per-family ledger adapter; only the EVM one reads | — |

## Decision of the product owner on sending

Recorded here because the plan requires an explicit approval for signing and sending (gate (d)).

- On 12 November the product owner asked for the developer portal to create Atoms and
  delegation sessions from the browser. The portal was built with a path in which the connected
  wallet sends the prepared transaction after a successful simulation.
- On 12 November, after reading the plan, the product owner decided that **sending is behind a
  switch that is off by default**. With the switch off the portal prepares, simulates and
  exports; it does not ask a wallet to send anything, including a token approval. The switch is
  set per network by the operator of the portal.
- Asking the wallet to **sign typed data** was not put behind the switch. A signature sends
  nothing to a network.
- **Implemented and checked on 12 November** (ATP-Dashboard-Client `a65fa47`). The variable
  `ATP_SEND_NETWORKS` lists the networks that may send; unset means none, and a network with
  no recorded deployment never sends. One production build was started three times: with the
  variable unset the portal exported, with `bsc-testnet` listed it offered sending, and with
  only an undeployed and an unknown id listed it exported. In browser runs with sending off, a
  mock wallet recorded no send request across the Atom, session, approval and offer-checkout
  flows, and the exported transaction equalled the one the server prepared.

This is a product decision about one application. It does not satisfy gate (c) or gate (d):
no deployment is authorised for real operations, and no approval process for individual
operations exists. Turning the switch on for a network is the operator's act and is not
authorised by this page.

In every mode the portal holds no key, its server signs nothing and broadcasts nothing, and no
transaction was broadcast during its development or tests.

## Not verified

- Anything against the Sinera account service or its sign-in provider: the account session ran
  only against a local stand-in.
- A wallet-signed creation reaching a successful simulation, a mined token approval, and any
  real send: no funded key was used.
- Anything on Solana, on a mainnet, or on a public deployment of either application.

## What this page does not change

- The verdict stays `LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED`.
- Gates (a) to (d) of the plan keep the status its table and the
  [merge status](merge-status-2026-11-12.md) give them.
- The BSC Testnet record stays dated evidence, not a deployment authorised for real operations.
