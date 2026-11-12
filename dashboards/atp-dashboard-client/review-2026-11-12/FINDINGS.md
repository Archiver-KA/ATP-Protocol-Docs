# Findings

Review of `Archiver-KA/ATP-Dashboard-Client` at `a65fa47`. See [README.md](README.md) for scope
and method.

## PR-01 — open routes multiply into upstream RPC calls with no limit (Low)

**Where.** `src/app/api/atp/*`, `src/lib/atp/write/*`.

**What.** The API has no authentication by design, and the scope cookie is set by the caller,
so it is no barrier. One request costs about 30 upstream calls for `prepare-creation`, 53 for
`prepare-session`, 77 for `finalize-creation`, and at least one for a lookup of an invented
hash. Nothing bounded how often a client could ask.

**Reproduction.** With the server's RPC pointed at [poc/rpc-count.mjs](poc/rpc-count.mjs):

```
for i in $(seq 1 20); do curl -s -o /dev/null -H 'content-type: application/json' \
  -b "atp-scope=$A" -d @prep-body.json http://127.0.0.1:3201/api/atp/prepare-creation & done; wait
curl 127.0.0.1:4555/__counts
→ {"total":556,"counts":{"eth_chainId":1,"eth_getBlockByNumber":35,"eth_getCode":360,"eth_call":160}}
```

Twenty requests in 4.6 seconds, all answered 200, 556 upstream calls.

**Impact.** The node quota shared by every user of the portal can be spent by one client. No
data is exposed and no funds are involved, hence Low.

**Fix (`50a9a20`).** `src/app/api/atp/_lib/limits.ts`: a budget per client, a budget for
everyone together and a cap on requests in flight, with route weights in proportion to their
upstream cost; a refused request gets 429 with `Retry-After`. The client address comes from
`X-Forwarded-For`, which can be forged without a trusted proxy; forging it escapes only the
per-client budget. The counts are per server process.

**Left open.** Deployment verification is repeated on every request and could be cached for a
few seconds.

## PR-02 — a stale prepared transaction can be sent after the terms were edited (Low)

**Where.** `src/app/(dashboard)/delegations/new/_components/create-session-flow.tsx`,
`src/components/write/use-step-history.ts`; the same pattern in `create-atom-flow.tsx`.

**What.** The wizard keeps the prepared transaction when the form is edited. Going back to
Terms, changing a value and using the browser's Forward button lands on Send with the
transaction prepared from the earlier values. The Send step shows a headline, not the caps, and
nothing prepares or simulates again.

**Reproduction.** [poc/pw-stale.cjs](poc/pw-stale.cjs) on an instance with sending enabled:

```
reached send; first prepare maxPerAtom = 2000000000000000000
terms form now shows maxPerAtom = 1 (prepare calls so far: 1)
after forward, hash = #send  send-step visible: 1
eth_sendTransaction captured: 1 ; sent.data == data prepared with maxPerAtom=2 : true | prepare calls total: 1
```

**Impact.** The wallet is asked to send terms the form no longer shows. It needs the user's
own navigation and a confirmation in the wallet, and it is reachable only where sending is
switched on, hence Low. It breaks the claim that what is sent is what was reviewed.

**Fix.** Pending. Clear the prepared result whenever the terms change, and refuse to simulate
or send unless the prepared result was built from the terms now on screen. Not reproduced in
the Atom wizard for lack of a funded payer; the code has the same shape and gets the same fix.
