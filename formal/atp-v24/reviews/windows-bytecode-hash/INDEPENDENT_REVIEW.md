# Bounded review of the Keccak stdin change

Reviewed `verify_deployment.py` against the retained `before/verify_deployment.py`.
The transport change replaces `cast keccak <data>` with `cast keccak` and passes the
complete data through stdin. It rejects missing/extra Keccak data arguments; local
`calldata` and `abi-encode` commands, error handling, timeout and returned digest
processing remain unchanged. No bytecode is split, truncated or stripped of metadata.

No blocker was found for the current canonical hex and single-line source-literal inputs.
This avoids the Windows command-line size limit for a full runtime hex string. The
authored tests inspect exact transport of a 24,480-byte fixture and check empty/text
Keccak vectors; the coordinator reported the local suite passing and retained the
original WinError206 failure. This independent pass inspected source/tests only and
did not itself invoke cast or RPC.

The review concerns the stdin delta only. Subsequent optional RPC batching is a separate
change and has separate tests. Existing local encoder/RPC trust boundaries are not
changed into broader guarantees. Old source-bound evidence retains its original helper
hash; new readback runs must record the current helper bytes.
