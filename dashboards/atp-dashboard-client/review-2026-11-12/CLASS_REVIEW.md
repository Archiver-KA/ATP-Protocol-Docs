# Class sweep, observations and rejected candidates

## Sweep

| Class | What was checked | Result |
|---|---|---|
| Request-driven load | Upstream calls per route, body and field size caps, snapshot caching | PR-01. Body cap of 16 KiB holds for declared and chunked bodies; the ledger snapshot is built once and kept 60 s |
| Input validation | About 40 malformed bodies, queries and path segments | All answered 4xx except two cases listed as observations |
| Server-side request forgery | Anything that picks a URL, host or RPC from a request | None: endpoints come from the environment, the network id from a fixed list |
| Redirects and header injection | The network link and the proxy with hostile paths, hosts and encodings | None |
| Script and HTML injection | Query, path, cookie and chain strings in the page; `href` built from data | None |
| Cross-site requests and cookies | API with foreign, null and absent origins; server actions; state-changing GETs; cookie flags | API and actions refuse cross-site callers. Two observations |
| Framing and headers | Framing rules on every route; other response headers | Claim holds; gaps listed as observations |
| Transaction integrity | What is compared before sending; the simulate-then-send gap; approval amounts | PR-02 and three observations |
| Send switch | Both wizards with the switch off; direct calls; the flag per request | No send path found with the switch off |
| Intent signatures | Local verification of typed data, length checks, contract-wallet signatures | Fail closed. A pasted-signature flow was not run against the chain |
| Secrets and configuration | The browser bundle, logs under injected failures, the stand-in gate over 16 hostile base URLs | Nothing leaked; the gate holds |
| Account session | Where the token is sent, redirects, key display | Token goes only to the configured base and redirects are refused |
| Dependencies | `pnpm audit --prod`; tarball hashes against the vendor record | 13 advisories, all transitive; tarballs match |
| Failing open | Error paths in routes and the write layer | None, apart from one fallback listed below |

## Observations (hardening, not vulnerabilities)

| Observation | Disposition |
|---|---|
| A body that is not valid UTF-8 answered 500 | Fixed at `50a9a20`: 400 |
| `intentDeadline` had no upper bound: an absurd value cost 29 upstream calls before failing | Fixed at `50a9a20` |
| The framing exemption matched by prefix, so unused paths such as `/embed/offers` carried neither framing header | Fixed at `50a9a20`: exact path |
| No `nosniff`, referrer policy or permissions policy on pages; the framework named itself in a header | Fixed at `50a9a20` |
| No cookie had `Secure` | Fixed at `50a9a20`: set when the site is served over HTTPS |
| Before sending, the browser checks value, chain id, target, selector and sender, but not the call arguments; only the approval is decoded and checked | Fixed at `79f61ba`: the browser re-derives the calldata from the reviewed terms and requires byte equality |
| The expected target falls back to the server's own answer when the network record lacks the module; typed-data domain, signer and token are not pinned to the network record; the outcome check compares the id only | Fixed at `79f61ba`: no fallback; typed data pinned to the network record and the terms on screen; the outcome check also compares sender, seller and value |
| The wallet is asked to send without a chain id in the request; a successful simulation has no maximum age | Fixed at `79f61ba`: the request carries the chain id; a simulation older than 120 seconds must be run again |
| A GET with `?network=` sets the network cookie, so a link can switch a visitor's network | Accepted: the value is one of a fixed list, the cookie is HttpOnly and the page shows the network |
| The scope and session cookies are readable by script | Accepted by design: they filter public data and the page reads them |
| No script content-security policy | Open: needs nonces with this framework |
| No HSTS | For the hosting layer; the application is not deployed |
| The development stand-in answers any origin with a fixed token | Accepted: fake data, loopback only, never in a production build |
| The RPC host is shown in the interface; a provider that puts a key in the host name would leak it | Open: document that the endpoint must not carry a key in its host |
| 13 transitive advisories (6 high) through the sign-in SDK and a build-time CLI listed as a runtime dependency | Partly fixed at `44a767e`: the CLI is a development dependency; 11 advisories remain through the sign-in SDK |
| The vendor record names commit `ac22f16` while the tarball's own provenance names `8782011` | Explained, and recorded at `44a767e`: `ac22f16` is the repository commit the package was built from; `8782011` is the contract source the SDK pins |

## Rejected candidates

1. Open redirect through the proxy with `//host`, `/\host`, encoded backslash or a forged host header: every answer was a relative location.
2. Header injection through `?network=` or the path: the id is from a fixed list and control characters are encoded.
3. Cross-site request to the API: foreign, null and hostile origins all refused; no CORS header is ever sent.
4. Cross-site request to a server action: refused; a request with no origin is accepted but a browser cannot send one cross-site.
5. DNS rebinding against the same-origin check: it passes, but the attacker only reaches public data with their own cookie jar.
6. RPC endpoint leaking through an error message: eight injected failures all produced the generic unavailable message; logs carry the error name only.
7. Script injection through query, path, cookie or chain strings: nothing is reflected unescaped.
8. Account-API data in a link: the link is anchored to this origin; wallet icons must be image data URLs.
9. Server-side request forgery: no request chooses an endpoint.
10. Prototype keys in a body: refused as unknown fields.
11. Dust Atoms to bloat someone's list: costs the attacker gas and tokens, and the data is public.
12. Unlimited approval: the approval call is pinned to the vault and the exact amount.
13. Reaching a send with the switch off: not found.

# Second pass: the Domain section

## Sweep

| Class | What was checked | Result |
|---|---|---|
| Signature scheme | Every field of the offer and its items against the signed types; anything displayed that is not signed; chain and network binding; replay after expiry; malleable and oversized signatures; the contract-wallet path | All fields are signed. No verifying contract in the signing domain: observation |
| Parsing | Letter case, Unicode look-alikes, surrogates, exponent and negative numbers, extra and prototype fields, length and item limits, decode cost | Two observations |
| Terms from link to request | Card, checkout and the request sent for preparation; item selection with missing, unknown and repeated ids; price display against the signed value | The request equals the offer's terms; item selection never guesses. PD-02 |
| Injection | Markup, script, style and link payloads in every text field, in the card, the checkout, the seller's lists and the generated snippet | None: all rendered as text; the snippet parses to one frame with fixed attributes |
| Framing and cross-origin | What an embedding page can do; opener and referrer of the opened tab | Nothing found: the tab opens with no opener and no referrer |
| Open endpoint | Upstream calls per card request, caching, behaviour when the node stalls | PD-03 |
| Phishing surface | What the card and checkout show to tell one seller or token from another | Observation |
| Browser storage | Hostile and corrupt records, key collisions, a record marked active without a valid signature, the list limit | PD-01 and two observations |
| Send switch | Offer checkout with sending off | No send path |

## Observations

| Observation | Disposition |
|---|---|
| The card showed the seller as a shortened address, no token contract and no test-token marking; a green "verified" badge shows for any signer; titles accepted text-reordering and zero-width characters | Fixed at `6761564`: whole address, token with contract, test-token label, wording that says what the signature shows; plain text only |
| The fallback to the server's clock was said only in a hover text | Fixed at `6761564`: stated in the card |
| A lone surrogate in a title verified against a signature made over the replacement character | Fixed at `6761564`: refused |
| The price pattern admitted values above 256 bits (verification failed closed) | Fixed at `6761564`: bounded |
| Two references equal as 32-byte values but different in letter case passed the duplicate check | Fixed at `6761564` |
| The list limit silently dropped the oldest record, which could be an active offer | Fixed at `6761564`: a full list refuses a new draft |
| The stored list marks a record active when a signature is present, without checking it; the public card refuses it | Open: check the signature when listing |
| The checkout's saved-draft key names the offer by id and item, not by its contents | Covered at `79f61ba`: a restored result is used only when its fingerprint equals the terms on screen |
| The signing domain has no verifying contract, so the signature is bound to the chain, the name, the version and the network id in the message, not to this site. Another site could ask a seller to sign an identical offer; the seller sees every field and the offer authorises nothing on-chain | Accepted |
| A `?network=` link sets the network cookie on any path including the card; browsers drop it in a cross-site frame, so the card stays cookie-free in practice | Accepted |

## Rejected candidates

14. Injection of markup, script, style or links through offer text: rendered as text everywhere.
15. Leak through the opened tab: no opener, no referrer.
16. Framing the checkout or the dashboard: refused; only the exact card path may be framed.
17. Tampering with the item selection: a chooser, never a guess.
18. Replay after expiry, on another chain or network, with the earlier format's signing domain, or in another token: all refused.
19. Signature malleability: variants either verify the same offer, with nothing keyed by signature, or fail closed.
20. Float, exponent, negative, leading-zero and prototype fields: refused or ignored.
21. A seller contract that approves everything shows as verified: it approves its own offers for its own address.
22. A checkout request differing from the offer: blocked by the exact-match guard.
23. A send with the switch off from an offer checkout: no path.
