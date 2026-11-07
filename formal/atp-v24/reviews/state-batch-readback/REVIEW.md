# Independent review of batched state readback and Windows hashing

No blocking issue was found in the reviewed changes to `verify_deployment.py`.
Reviewed SHA256: `14a020be864860898246ad9e23997494c15f7bf550be4457551d4ba3b7cfc9d4`.
The comparison baseline is the retained pre-fix file at
`reviews/windows-bytecode-hash/before/verify_deployment.py`, SHA256
`2b1892f5bac9f7094083a12925218c0fd32349c5aa74a18036be5e6d4c011c0f`.

All **24 authored tests and 8 independent controls passed**. Result:
`runs/20260920T153604355696Z/result.json`, SHA256
`91ae30053887209aba292ee3b4e7445c8891f570887c6f9c7624919c0002c146`.
Verifier, tests, review script, interpreter, local encoder and independent Keccak
implementation bindings were unchanged before/after the run.

The Windows fix sends the entire Keccak input through stdin with a short command
line. It does not truncate, split or remove metadata. Besides the author's empty/text
vectors and argument-boundary controls, the review compared three real long inputs
(24,480 and 24,576 bytes) against the existing PyCryptodome Keccak implementation.
All hashes agreed. The full hex inputs exceed the Windows command-line limit but
were not placed in the process command line.

The optional RPC batch method sends only `eth_call`, with `to`/`data` fields and an
explicit hex block number. It allocates IDs from the same counter as sequential
requests, accepts only exact integer IDs in the current request set, rejects
duplicates/missing/unknown/error replies and reconstructs the original request order.
Reversed responses and ID offsets spanning multiple batches passed; stale, string,
float, missing and malformed IDs/results were rejected. Provider details were not
included in transport error messages.

Every queued call in `external_preflight` and `state_readback` is an independent
comparison against a precomputed expected value. Neither routine uses a `call()`
return value to construct a later request. Local comparisons and synchronous code
reads retain their ordinary row positions while queued slots are filled at flush.
Independent controls compared sequential and batched rows across all ABI kinds for
batch sizes 1, 2 and 100; rows and failures were identical and every call retained the
same block. Malformed ABI data raises instead of becoming a passing check. A later
batch failure leaves pending/unfilled entries and propagates; main cannot publish a
successful report from that incomplete flush.

The CLI accepts sizes 0–100. Zero retains sequential `eth_call` execution, and invalid
sizes fail before public inputs or RPC are read. Flush occurs before the existing
pinned-block canonicality and chain rechecks. The change does not select a newer block,
retry against another block or silently downgrade failures to sequential reads.

This review used fake RPC responses and pure local encoders only. Live networking and
secret-file reads were forbidden by the test wrapper; no compiler, signing or broadcast
operation ran. It establishes bounded implementation behavior, not provider availability,
retention of the selected state snapshot, live state correctness or chain finality.
Existing sequential RPC validation and other pre-existing verifier behavior were not
expanded into a full new verifier audit.

Reproduce from the workspace root:

```powershell
.audit-tools/slither-venv/Scripts/python.exe -B formal/atp-v24/reviews/state-batch-readback/review_batch.py
```
