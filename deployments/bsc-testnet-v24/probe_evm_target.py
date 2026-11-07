"""Read-only chain-97 opcode observations using eth_call creation simulations."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROBES = [
    ("PUSH0", "5f60005260206000f3", 0),
    # Write 42 at memory 0; MCOPY 32 bytes from 0 to 32; return memory[32:64].
    ("MCOPY", "602a5f5260205f60205e60206020f3", 42),
    # TSTORE key 0 = 42; TLOAD key 0; return the loaded word.
    ("TSTORE_TLOAD", "602a5f5d5f5c5f5260205ff3", 42),
    # An ordinary non-blob eth_call has no blob hash at index zero.
    ("BLOBHASH_NO_BLOBS", "5f495f5260205ff3", 0),
    ("BLOBBASEFEE", "4a5f5260205ff3", None),
]


def main():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = HERE / "evm-target-evidence" / stamp
    out.mkdir(parents=True, exist_ok=False)
    runner_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    endpoint = None
    with (ROOT / ".audit-tools/testnet-secrets/legacy-test-wallets.env").open(encoding="utf-8") as stream:
        for line in stream:
            if line.startswith("BSC_TESTNET_RPC_URL="):
                endpoint = line.partition("=")[2].strip()
    if not endpoint:
        raise RuntimeError("Missing BSC testnet RPC configuration")
    observations = []

    def rpc(method, params):
        assert method in {"eth_chainId", "eth_getBlockByNumber", "eth_call"}
        request_data = {"jsonrpc": "2.0", "id": len(observations) + 1, "method": method, "params": params}
        request = urllib.request.Request(endpoint, data=json.dumps(request_data).encode(),
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                result = json.loads(response.read())
        except Exception as error:
            raise RuntimeError("RPC unavailable: " + type(error).__name__) from None
        if "error" in result:
            safe = {"errorCode": result["error"].get("code")}
        else:
            safe = {"result": result["result"]}
        observations.append({"request": request_data, "response": safe})
        return safe

    assert rpc("eth_chainId", [])["result"] == "0x61"
    block = rpc("eth_getBlockByNumber", ["finalized", False])["result"]
    tag = block["number"]
    results = []
    for name, code, expected in PROBES:
        response = rpc("eth_call", [{"data": "0x" + code, "gas": "0x186a0"}, tag])
        returned = response.get("result", "")
        word = int(returned, 16) if len(returned) == 66 and returned.startswith("0x") else None
        passed = word is not None and (word > 0 if expected is None else word == expected)
        results.append({"name": name, "initCode": "0x" + code, "expectedWord": expected,
                        "expectedRule": "positive" if expected is None else "exact",
                        "observedWord": word, "response": response, "passed": passed})
    assert rpc("eth_chainId", [])["result"] == "0x61"
    assert rpc("eth_getBlockByNumber", [tag, False])["result"]["hash"] == block["hash"]
    assert runner_hash == hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report = {
        "status": "OBSERVED_SUPPORTED" if all(x["passed"] for x in results) else "INCOMPLETE_OR_UNSUPPORTED",
        "observedAtUtc": datetime.now(timezone.utc).isoformat(), "chainId": 97,
        "blockNumber": int(tag, 16), "blockHash": block["hash"],
        "blockTimestamp": int(block["timestamp"], 16), "runnerSha256": runner_hash,
        "probes": results, "rpcObservations": observations,
        "primaryContext": "https://github.com/bnb-chain/bsc/blob/master/params/config.go",
        "limits": [
            "Read-only eth_call simulations; no transaction, contract deployment or persistent write.",
            "Five tiny opcode behaviors only, not full BSC/Ethereum semantic equivalence or ATP deployment simulation.",
            "Provider correctness is assumed; chain ID and finalized block hash were rechecked.",
            "Gas costs, code-size limits, constructor arguments and real ATP runtime remain separate checks.",
        ],
    }
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "result": str(out / "result.json"), "probes": results}, indent=2))
    return 0 if report["status"] == "OBSERVED_SUPPORTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
