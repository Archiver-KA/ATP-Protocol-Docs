# ATP Explorer — internal security review, 13 November 2026

Status: **6 CONFIRMED FINDINGS (1 High, 3 Medium, 2 Low), 10 REJECTED CANDIDATES.** The High
finding is closed by removing the leaked material from the source. Dispositions are in the
table; the lines marked "in progress" are updated when the fix is verified.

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
| EX-04 | Medium | The client identity for the load limits was the first `X-Forwarded-For` entry, which a client controls: the shared budget could be drained and a chosen address locked out | Fix in progress |
| EX-05 | Low | The transaction page presented a transaction as a protocol transaction even when the deployment check failed | Fix in progress |
| EX-06 | Low | When the ledger could not be read, the server log carried the RPC endpoint URL | Fix in progress |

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

### EX-05 and EX-06 (Low)

See the table. EX-05 was reproduced with the forwarder returning different code for one
module: list pages withheld data, the transaction page did not. EX-06 was reproduced with the
forwarder answering 429 at start-up.

## Observations (hardening)

| Observation | Disposition |
|---|---|
| RSC requests were counted by the page-load limiter although the comment said otherwise | In progress |
| The page-level over-budget state answers 200, not 429 | Accepted: a streamed page cannot set the status; the proxy answers 429 for full page loads |
| A transaction sent moments ago can be remembered as not found for 30 seconds | In progress: shortened |
| An encoded separator after a hash reaches the page instead of the proxy's 404 | In progress |
| The RPC host name is displayed | Documented: use an endpoint without a key in its host name |
| A build-time CLI is listed as a runtime dependency; three advisories reach production through it | In progress |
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
the in-flight cap; behaviour behind a real reverse proxy or CDN.
