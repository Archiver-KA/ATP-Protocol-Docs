# Bounded review of future runner changes

No blocking issue was found in the reviewed cache-prefix and exact-check-selection
changes. This is an implementation review with 19 passing synthetic controls;
it did not launch WSL, Python toolchain processes, a compiler or solver, and does
not establish successful operation of a future proof run.

Reviewed SHA256 pins:

| File | SHA256 |
| --- | --- |
| `source-proof-runner.py` | `97a7d60434607a0dfcfe386d8487a9a2a8fa399adb40fbf12cc069ed4faf9de9` |
| `source-proof-worker.py` | `c08cc5a4614e37156bf3e641250e6b4307df34d5f63bf6bfb2fc6eeb5711ea2c` |
| Unchanged observer | `3b8811d4603958c30ae39ab1faf0a935742b361aff1f8b98df13b96408a92a9b` |

**HOBS-02 implementation correction:** the host creates a new invocation-specific
outer prefix with `mkdir` without reuse, then starts the worker with `env -i`,
`PYTHONPYCACHEPREFIX`, disabled bytecode writes/user-site and unbuffered output.
The worker checks actual `sys.pycache_prefix`, flags, prefix emptiness and its
runner-owned path. It creates a separate fresh namespace prefix; the probe and
observer commands receive the same explicit guards. The prefix is checked again
before the observer command and both prefixes are checked after completion.
Thus the launch construction excludes the previously installed timestamp caches
from ordinary source imports. Future run evidence must still demonstrate these
checks; the correction does not retroactively attest historical imports.

**Exact selection:** names come from captured harness bytes. Empty discovery,
duplicates/overloads, wrong declared counts and unknown requested names are
rejected. Full and selected lists are retained, and the anchored expression
`^(?:selectedName)\(` excludes prefix/suffix sibling names. Pinned Halmos
`__main__.py` lines 1698–1703 honors a leading `^` directly, and lines 1850–1851
apply it to full ABI signatures. Worker acceptance still requires the exact
selected result-name set; one selected function cannot be presented as the
complete lane. Resuming a prepared snapshot cannot change the selection.

**Scope remains explicit:** composition records finite-case coverage as `PENDING`;
its minimum loop bound of 64 does not relax the zero-reported-cutoff requirement.
Observer semantics, assertions and harness domains are unchanged. A normal SAT
witness remains existential and cannot convert timeout/error/absent assertions
into acceptance. The retained Vault failure remains untouched.

The [independent controls](future-runner-controls/20260920T141747284011Z/result.json)
have SHA256 `7855129dbb31de4769bf308810355149bd1ed640971d028e41aaddb3c99b1b0d`.
They execute only selected pure helper ASTs, using synthetic prefix fixtures and
the actual captured harness texts. All reviewed hashes remained unchanged.
The [reviewer](review_future_runner.py) records its own source hash and makes no
process-isolation, compiler, deployed-bytecode or whole-protocol proof claim.
