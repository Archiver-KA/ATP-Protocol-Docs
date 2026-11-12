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

**Fix (`79f61ba`).** Every prepared, signed, approved or simulated result carries a
fingerprint of the terms it was built from and is used only while that equals the fingerprint
of the terms on screen; otherwise the step says the terms changed and offers to prepare again.
The send helper and the export step take both fingerprints and refuse on a mismatch. The same
scenario was run for the Atom wizard with the recorded buyer, for the export step with sending
off, and for a draft restored after a reload.

## PD-01 — a malformed stored draft crashes the Drafts tab and cannot be deleted (Low)

**Where.** `src/lib/caem/store.ts` (`cleanRecord` checked only that `form.items` is an array);
crash in `src/app/(dashboard)/domains/_components/offers-tab.tsx` (`toRow`).

**Reproduction.** [poc-domain/pw5.cjs](poc-domain/pw5.cjs): with the storage key for the
seller's offers set to a version-2 record whose form is `{"items":[null]}`, the Drafts tab and
the offer page show "This page failed to load" (`TypeError: Cannot read properties of null
(reading 'included')`). The same with a numeric token or an item with a numeric price.

**Impact.** A seller loses a page until they clear the site's data. It needs data in the
seller's own browser storage, which a later release that changes the form's shape could
produce by itself. No other user is affected.

**Fix (`6761564`).** The stored form is validated field by field and dropped when it is not
whole.

## PD-02 — a verified card for an offer the checkout cannot prepare (Low)

**Where.** `src/lib/caem/offer.ts`: `validateOffer` trimmed a reference only to test that it is
not empty and kept the raw value, which `offerToCreationRequest` then used; the checkout trims.

**Reproduction.** [poc-domain/pw3.cjs](poc-domain/pw3.cjs): an offer whose item reference is
`" ref with spaces "`, correctly signed. The card shows it as verified with a button; at the
checkout "Prepare" sends nothing and the page says the terms no longer match the signed offer.

**Impact.** No wrong payment is possible: the guard fails closed. The card promised something
the checkout refuses.

**Fix (`6761564`).** A reference or arbitration agreement with spaces around it is refused when
the offer is validated, so it cannot be signed and a link carrying one is not shown as valid.

## PD-03 — unauthenticated card requests cost upstream calls with no bound (Low)

**Where.** `src/lib/caem/verify.ts`: the chain's time was read before the signature was
checked; a failed account signature led to a code read and, for an address with code, a
contract call; none of it cached. The 6 and 8 second timeouts in the code did not hold inside
the server, where the main client's 25 seconds and two retries applied.

**Reproduction.** [poc-domain/t2.mjs](poc-domain/t2.mjs), [t4.mjs](poc-domain/t4.mjs),
[t6.mjs](poc-domain/t6.mjs) with [rpc-stub.mjs](poc-domain/rpc-stub.mjs): a made-up signature
for an account seller costs a block read and a code read per request; for a seller with code,
one more call; twenty parallel requests made sixty upstream calls. A seller contract whose
call stalls held the response for 25 seconds and was called three times.

**Impact.** The node quota and server connections shared by the portal can be spent by anyone
who can request a card. No data or funds are involved.

**Fix (`6761564`).** The signature is checked first, with no upstream call for an account
signature. Verification has its own client with one attempt and a 6 second timeout. The chain's
time is read at most once every 15 seconds. Results are remembered by link for 20 seconds, and
at most four contract-wallet checks run at once.

**Left open.** The card route has no per-client budget of its own; the limits above bound the
upstream cost per distinct link.
