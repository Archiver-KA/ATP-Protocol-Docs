"""Bind historical test-token CREATE transactions to live chain-97 receipts.

Only the RPC endpoint is loaded from the authorized local test credential copy.
No keys are parsed or used; no transaction/signature/faucet request is submitted.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEGACY = Path("C:/ORINA/ATPProtocol2/ATP2/foundry")
ARCHIVE = LEGACY / "broadcast/DeployTestnetTokenFaucet.s.sol/97/run-1780820952665.json"
TOKENS = {"0x8800279b4a5528628ef069698169c58b89377809",
          "0xbdca834a71f5bff1420eb5d1b0491d58a33141e5"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = HERE / "external-token-evidence" / ("creation-" + stamp)
    out.mkdir(parents=True, exist_ok=False)
    source = ARCHIVE.read_bytes()
    baseline = json.loads(source)
    assert baseline["chain"] == 97
    selected = [tx for tx in baseline["transactions"] if tx.get("transactionType") == "CREATE"
                and tx.get("contractName") == "OrinaTestStablecoin"
                and tx.get("contractAddress", "").lower() in TOKENS]
    assert len(selected) == 2 and {tx["contractAddress"].lower() for tx in selected} == TOKENS
    endpoint = None
    for line in (ROOT / ".audit-tools/testnet-secrets/legacy-test-wallets.env").read_text(encoding="utf-8").splitlines():
        if line.startswith("BSC_TESTNET_RPC_URL="):
            endpoint = line.split("=", 1)[1]
    assert endpoint, "Missing BSC testnet RPC endpoint"
    sequence = 0

    def rpc(method, params):
        nonlocal sequence
        assert method in {"eth_chainId", "eth_getBlockByNumber", "eth_getTransactionByHash",
                          "eth_getTransactionReceipt", "eth_getCode"}
        sequence += 1
        body = json.dumps({"jsonrpc": "2.0", "id": sequence, "method": method, "params": params}).encode()
        try:
            request = urllib.request.Request(endpoint, body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.load(response)
        except Exception as error:
            raise RuntimeError("Read-only RPC failed: " + type(error).__name__) from None
        if not isinstance(payload, dict) or "error" in payload or payload.get("result") is None:
            raise RuntimeError("Read-only RPC response unavailable: " + method)
        return payload["result"]

    def save(name, value):
        data = (json.dumps(value, indent=2) + "\n").encode()
        (out / name).write_bytes(data)
        return {"file": name, "sha256": sha(data)}

    assert rpc("eth_chainId", []) == "0x61"
    block = rpc("eth_getBlockByNumber", ["finalized", False])
    records = []
    for index, archived in enumerate(selected):
        tx = rpc("eth_getTransactionByHash", [archived["hash"]])
        receipt = rpc("eth_getTransactionReceipt", [archived["hash"]])
        assert tx["hash"].lower() == archived["hash"].lower() == receipt["transactionHash"].lower()
        assert tx["chainId"] == "0x61" and tx["to"] is None
        assert tx["input"].lower() == archived["transaction"]["input"].lower()
        assert tx["from"].lower() == archived["transaction"]["from"].lower()
        assert receipt["status"] == "0x1" and receipt["contractAddress"].lower() == archived["contractAddress"].lower()
        assert tx["blockHash"] == receipt["blockHash"] and tx["blockNumber"] == receipt["blockNumber"]
        assert int(tx["blockNumber"], 16) <= int(block["number"], 16)
        creation_block = rpc("eth_getBlockByNumber", [tx["blockNumber"], False])
        assert creation_block["hash"] == tx["blockHash"]
        runtime = rpc("eth_getCode", [receipt["contractAddress"], block["number"]])
        old_label = "USDT_TEST_MOCK" if index == 0 else "USDC_TEST_MOCK"
        old = json.loads((HERE / "external-token-evidence/20260918T070047355686Z/result.json").read_text())
        old_row = next(row for row in old["tokens"] if row["address"].lower() == receipt["contractAddress"].lower())
        old_runtime = (HERE / "external-token-evidence/20260918T070047355686Z" / (old_row["label"] + ".runtime.hex")).read_text().strip()
        assert runtime.lower() == old_runtime.lower(), "Runtime changed since executable comparison"
        records.append({"address": receipt["contractAddress"], "transactionHash": tx["hash"],
                        "from": tx["from"], "nonce": tx["nonce"], "creationBlock": tx["blockNumber"],
                        "creationBlockHash": tx["blockHash"], "creationInputMatchesArchive": True,
                        "runtimeUnchangedSinceComparison": True,
                        "archivedConstructorArguments": archived["arguments"],
                        "transaction": save(str(index) + "-transaction.json", tx),
                        "receipt": save(str(index) + "-receipt.json", receipt),
                        "archivedSelectedRecord": save(str(index) + "-archive-record.json", archived)})
    assert rpc("eth_getBlockByNumber", [block["number"], False])["hash"] == block["hash"]
    assert rpc("eth_chainId", []) == "0x61"
    assert ARCHIVE.read_bytes() == source
    result = {"status": "HISTORICAL_CREATIONS_CONFIRMED", "chainId": 97,
              "observedAtUtc": datetime.now(timezone.utc).isoformat(),
              "block": {key: block[key] for key in ("number", "hash", "timestamp")},
              "archivePath": str(ARCHIVE), "archiveSha256": sha(source),
              "runnerSha256": sha(Path(__file__).read_bytes()), "tokens": records,
              "limitations": ["Constructor argument labels come from the archive; the full creation input is independently matched on chain.",
                              "Does not resolve the previously retained CBOR metadata mismatch or reproduce legacy compiler output.",
                              "Not complete role history, deployed ATP provenance, token issuer endorsement or production approval.",
                              "RPC completeness/correctness is assumed. No signatures or transactions were sent."]}
    save("result.json", result)
    print(json.dumps({"status": result["status"], "result": str(out / "result.json")}))


if __name__ == "__main__":
    main()
