# Independent review of CREATE freshness and batched role readback

No blocking issue was found within the new optional mode and batching changes.
Reviewed `verify_role_history.py` SHA256:
`9b3eb27f6c93ed011a76576177e05497948a92411a03822e98f213df8e4a8f99`.
The comparison baseline is retained in `reviews/protocol-role-freshness/before`.
The stable batch dependency `verify_deployment.py` is SHA256
`14a020be864860898246ad9e23997494c15f7bf550be4457551d4ba3b7cfc9d4`.

All **37 authored tests and 8 independent controls passed**. Result:
`runs/20260920T154506113243Z/result.json`, SHA256
`d3543ba111f4d8cdebef7f60daa701be23979873f399d7cde63f4967f7dcfcb7`.
Before/after bindings for reviewed tools, tests, constructor/event sources,
interpreter and Python Keccak implementation were unchanged.

The retained creation report is checked against the exact broadcast/input/manifest
file hashes. The checker revalidates the full constructor inputs against bound compiler
sources, artifacts and ABI; it does not trust an earlier PASS string. Its complete
recomputed output must match the retained result. This independently passed on the
actual retained public deployment evidence, producing all six AccessControl runtime
templates. Forged PASS contents, changed public-input binding and changed constructor
source pins were rejected. The live role checker compares all current runtime bytes
with these templates, including immutable values and metadata.

Each of the six CREATE anchors binds the expected transaction hash, sender, nonce,
chain, value, gas fields, complete initcode and CREATE destination to a successful
receipt and canonical block transaction slot. Receipt logs must have consistent
transaction/block identity and ordering. Exact constructor role emissions match the
pinned constructor and AccessControl sources: registry admin/governance/pauser and
pauser-admin change; fee-policy admin/policy admin/token guardian; asset admin/issuer;
and the single initial admin grants for vault, delegation manager and settlement engine.
Cross-module constructor events and role events preceding the CREATE in the same block
were rejected by independent controls.

Every constructor role log from each anchor must appear identically in the queried
range logs. Existing event reconstruction still rejects duplicate/discontinuous
events, reconstructs unknown roles instead of discarding them, rejects roles outside
the allowlist, and compares complete member/admin sets with pinned-block reads. All
queried event transactions are checked against their full receipt role-log contents.
This still assumes a truthful, complete provider; it is not independent proof that
an unreported later transaction or log does not exist.

Batched role calls use the supplied bound encoder and the reviewed strict base RPC
batch transport. They retain the selected block and ordinary check positions. Flush
precedes the final block-hash and chain checks. An independent mocked main-path run
verified that a changed final block hash produces a failed report. That plumbing fixture
uses a reduced synthetic module/role set; the separate real-artifact validation and
six-constructor controls cover the full module set.

The optional mode explicitly records
`freshnessEvidenceMode=CANONICAL_OUTER_CREATE_AND_CONSTRUCTOR_LOGS` and
`historicalCodeAbsenceChecked=false`. Independent main-path controls verified that no
historical code query or `.absentBeforeDeployment` PASS is invented. The default
historical-absence mode remains available. CREATE freshness relies on ordinary chain
CREATE collision/initialization semantics, pinned source semantics and no privileged
state rewrite; these assumptions are stated in the tool output.

Only fake RPCs, retained public files and local Python Keccak were used in this review.
The wrapper prohibited subprocess execution, live networking and secret-file reads.
No production/verifier source was edited. This review does not itself establish live
role state, finality, controller independence, canary/soak completion or unpause readiness.

Reproduce from the workspace root:

```powershell
.audit-tools/slither-venv/Scripts/python.exe -B formal/atp-v24/reviews/role-freshness-independent/review_freshness.py
```
