# ATP Explorer — internal security review, 13 November 2026

Status: **6 CONFIRMED FINDINGS (1 High, 3 Medium, 2 Low), 10 REJECTED CANDIDATES. ALL SIX
FIXED AND RE-TESTED** (last fix at `783e0b3`). The High finding is closed by removing the leaked
material from the source. Dispositions are in the table.

This is an internal engineering review in the manner of the protocol's own
[bug hunt of 6 November](../../../audit/bughunter-2026-11-06/README.md). It is not an
independent audit and closes no gate. The application is not deployed anywhere.

## Scope and method

`Archiver-KA/ATP-Explorer` (named `ATP-Dashboard` until 13 November) at commit `c7badf8`: the
public explorer as first converted, with the internal views behind a switch. One reviewer,
working from a production build of that commit in a separate directory, with a second instance
with the switch on for comparison and a counting forwarder in front of the public RPC
([poc/rpc-forwarder.js](poc/rpc-forwarder.js)). Six claims were tested and ten classes swept. A
candidate became a finding only with a concrete path, a root cause in the repository, no
reliance on a trusted privilege, and a reproduction that was run.

## Findings

| ID | Severity | Summary | Disposition |
|---|---|---|---|
| EX-01 | High | With the switch off, the whole release record was served to every visitor in a static JavaScript file | Closed at `260b051`: the material is no longer in the source |
| EX-02 | Medium | The Verification page printed the library's error text, which can carry the RPC endpoint URL | Fixed at `edbc313` |
| EX-03 | Medium | The Verification page could show "the chain matches" while the library's result was a failure | Fixed at `edbc313` |
| EX-04 | Medium | The client identity for the load limits was the first `X-Forwarded-For` entry, which a client controls: the shared budget could be drained and a chosen address locked out | Fixed at `783e0b3` |
| EX-05 | Low | The transaction page presented a transaction as a protocol transaction even when the deployment check failed | Fixed at `783e0b3` |
| EX-06 | Low | When the ledger could not be read, the server log carried the RPC endpoint URL | Fixed at `783e0b3` |

### EX-01 — the release record in a client chunk (High)

A client component imported a constant from `src/lib/atp/networks.ts`, and that module
imported the fixtures at module scope. The bundler therefore put the release gates with their
statuses, the note that a gate was reopened by an unresolved Medium finding, the 57 conformance
rows, the deployment limitation notes and the names of source documents into a static chunk
that every page references. The HTML, the RSC payloads and the prefetch responses were clean;
only the chunk leaked, and the runtime switch could not affect it, because a static file is
built once.

Reproduction: fetch any page, take the chunk URL it references, fetch the chunk (200, about
134 kB) and search it for a gate title or `ATP-C01`.

Why it matters: the release record includes unpublished findings, and the application is meant
to be public. The supervisor's own check before the review had searched the HTML of every
route and reported no leak; it had not searched the static files.

Disposition: the owner decided the material must not be in the repository at all. At `260b051`
the release record, findings, conformance rows, authority warnings, deployment notes,
references to internal documents and the switch itself were removed from the source. A check in
the repository scans every tracked file for that material, and the production build output
(`.next`, static chunks included) was searched and is clean. The removed records are kept in
[../release-record-export/](../release-record-export/README.md). The repository's git history
still contains them; the public explorer is to be published from a new repository with a new
history.

### EX-02 and EX-03 — the Verification page (Medium)

The page ran the library's verification and its own row-by-row comparison separately. When the
library's pass failed for a transient upstream error, the page printed the error text (viem
puts the endpoint URL and the request body in it) and still showed the green "matches" banner
from its own rows. At `edbc313` the page makes no comparison of its own: it lays out the rows
the SDK's `inspectDeployment` returns, the banner follows the SDK's result, a read failure
shows a fixed "could not be read" state, and no library error text is rendered.

### EX-04 — forgeable client identity (Medium)

With distinct forged `X-Forwarded-For` values, 420 requests that cost nothing upstream drained
the budget shared by all lookups and every other visitor got 429; 40 requests naming one
address locked that address out; requests without the header all shared one key.

Fix (`783e0b3`): the header is not read unless the operator says how many reverse proxies stand
in front of the application (`ATP_TRUSTED_PROXY_HOPS`, default 0). With N proxies the client is
the entry N places from the right end, and it must be an IP address; entries to its left are
never read. A request with no client address has no budget of its own and shares no key with
other callers: the shared budget and the cap on reads at once bound it. The shared budget is
spent only where an upstream read is about to start, so requests that cost nothing upstream
cannot drain it.

Re-test on a production build of `783e0b3`, with one trusted proxy: 100 page loads from one
address with a different forged left entry each time gave 31 answers of 200 and 69 of 429, and
another address still got 200; 100 loads naming a victim address on the left were limited as
the sender (30 and 70), and the victim itself got 200. With no trusted proxy, 80 loads with
rotating forged values all got 200 from the remembered answer: the header had no effect.

Residual, by design and documented for operators: without a trusted proxy the application
cannot tell clients apart, so one caller can use up the shared budget of upstream reads for
everyone. The application must be reachable only through the proxies counted in the setting.

### EX-05 and EX-06 (Low)

EX-05 was reproduced with the forwarder returning different code for one module: list pages
withheld data, the transaction page did not. EX-06 was reproduced with the forwarder answering
429 at start-up.

Fix of EX-05 (`783e0b3`): while the deployment does not match its record, the transaction page
shows only what the node reports (hash, status, block, sender, recipient), says that the
protocol reading is withheld and links to the Verification page. Re-test with a stub that
alters every `eth_getCode` answer: the notice and the five facts were shown, and the "What it
did" and "Protocol events" sections were absent; with the unaltered endpoint both were present.

Fix of EX-06 (`783e0b3`): an error from the RPC client is never kept as the cause of the
application's own error. Only its class name and its one-line short message are kept, in a new
error. Re-test with a stub answering 500 and a marker string in the endpoint path: across 13
pages the marker and the endpoint's port appeared in no response and in no line of the server
log; the log's cause line read `Error [HttpRequestError]: HTTP request failed.`

## Observations (hardening)

| Observation | Disposition |
|---|---|
| RSC requests were counted by the page-load limiter although the comment said otherwise | Fixed at `783e0b3`: the framework removes its own markers before the proxy runs, so page loads are told by the browser's Fetch Metadata headers. A caller that forges them passes this coarse check only, not the limits on upstream reads |
| The page-level over-budget state answers 200, not 429 | Accepted: a streamed page cannot set the status; the proxy answers 429 for full page loads |
| A transaction sent moments ago can be remembered as not found for 30 seconds | Fixed at `783e0b3`: 5 seconds |
| An encoded separator after a hash reaches the page instead of the proxy's 404 | Fixed at `783e0b3`: `%2f`, `%5c` and trailing characters answer 404 |
| The RPC host name is displayed | Documented: use an endpoint without a key in its host name |
| A build-time CLI is listed as a runtime dependency; three advisories reach production through it | Fixed at `783e0b3`: moved to development dependencies; one production advisory remains (`ws`, through `viem`) |
| `/lookup` redirects on the client, not with a 307 | Accepted |

## Rejected candidates

Open redirect or header injection through `?network=`; script or link injection through the
query, locators, transaction data or token symbols; hostile event data or revert strings;
parsing edge cases (hex case, Unicode, over-long or repeated values, encoded bytes); reaching
`/release` by case, trailing slash or prefetch headers; source maps; framing; unbounded caches;
a stale snapshot shown as current; cookie flags. Each failed the first test: no path to a
harmful effect was found.

## Not checked

Real browser behaviour; a rebuild of the vendored SDK from source; slow-upstream behaviour and
the in-flight cap; behaviour behind a real reverse proxy or CDN (the re-tests wrote the header
by hand, as a proxy would).

## The same two faults in the developer portal

EX-04 and EX-06 came from code the developer portal (`Archiver-KA/ATP-Dashboard-Client`) shares
in kind: its API limiter keyed clients by the first `X-Forwarded-For` entry, and its errors
kept the RPC client's error as their cause. Both were fixed the same way at `c1608a7`. Re-test
on a production build: with one trusted proxy, 60 API requests from one address with rotating
forged left entries gave 40 answers and 20 refusals with status 429, another address was served,
and a victim address named on the left was not affected; requests with a value that is not an
id cost no upstream call (30 requests, call count unchanged), and each made-up hash cost exactly
one. With a stub answering 500 and a marker in the endpoint path, the marker appeared in no
response and no log line across six pages and four API calls.
