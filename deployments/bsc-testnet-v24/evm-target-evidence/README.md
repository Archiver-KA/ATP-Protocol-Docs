# Chain-97 EVM target observations

The [18 September result](20260918T072056496069Z/result.json) records five successful,
read-only `eth_call` creation simulations at a pinned finalized BSC testnet block:
PUSH0, MCOPY, TSTORE/TLOAD, BLOBHASH with no blobs, and BLOBBASEFEE. Expected memory
return words are recorded beside the complete small initcode payloads. Chain ID
97 and the finalized block hash were checked again at completion.

The current [official BSC chain configuration](https://github.com/bnb-chain/bsc/blob/master/params/config.go)
lists the Chapel Cancun activation and subsequent forks. The live observations
provide additional evidence that this endpoint executes the probed instructions.
They do not establish every Cancun semantic detail, gas schedule, code-size rule,
compiler correctness or compatibility of every ATP constructor. The full frozen
deployment script still needs its own simulation and gas assessment.

No transaction was signed or submitted, and no persistent state was changed.
[The runner](../probe_evm_target.py) loads only the configured RPC field, restricts
methods to reads and omits endpoint details from public evidence and errors.
