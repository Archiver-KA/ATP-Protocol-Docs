"""Read-only review of the two historical BSC testnet faucet-token candidates.

Loads only the RPC field from the user-authorized local secret copy; never uses keys.
No transaction, signature, role change, faucet claim or token approval is sent.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import urllib.request

from eth_abi import decode
from eth_hash.auto import keccak

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEGACY = Path("C:/ORINA/ATPProtocol2/ATP2/foundry")
TOKENS = {
    "USDT_TEST_MOCK": "0x8800279B4a5528628ef069698169C58B89377809",
    "USDC_TEST_MOCK": "0xbdcA834A71F5BFF1420eb5D1B0491d58a33141E5",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = HERE / "external-token-evidence" / stamp
    out.mkdir(parents=True, exist_ok=False)
    rpc_url = None
    for line in (ROOT / ".audit-tools/testnet-secrets/legacy-test-wallets.env").read_text(encoding="utf-8").splitlines():
        if line.startswith("BSC_TESTNET_RPC_URL="):
            rpc_url = line.split("=", 1)[1]
    if not rpc_url:
        raise RuntimeError("BSC testnet endpoint not configured")
    sequence = 0

    def rpc(method, params):
        nonlocal sequence
        assert method in {"eth_chainId", "eth_getBlockByNumber", "eth_getCode", "eth_call"}
        sequence += 1
        body = json.dumps({"jsonrpc": "2.0", "id": sequence, "method": method, "params": params}).encode()
        try:
            request = urllib.request.Request(rpc_url, data=body, headers={"Content-Type": "application/json"})
            result = json.loads(urllib.request.urlopen(request, timeout=30).read())
        except Exception as error:
            raise RuntimeError("RPC read failed; endpoint details suppressed: " + type(error).__name__) from None
        if "error" in result:
            raise RuntimeError("RPC error code " + str(result["error"].get("code")))
        return result["result"]

    assert rpc("eth_chainId", []) == "0x61", "Wrong chain; expected BSC testnet97"
    block = rpc("eth_getBlockByNumber", ["finalized", False])
    tag = block["number"]
    artifact_path = LEGACY / "out/OrinaTestStablecoin.sol/OrinaTestStablecoin.json"
    artifact_raw = artifact_path.read_bytes()
    artifact = json.loads(artifact_raw)
    metadata = json.loads(artifact["rawMetadata"])
    (out / "OrinaTestStablecoin.artifact.json").write_bytes(artifact_raw)
    sources = []
    for name, item in metadata["sources"].items():
        path = (LEGACY / name).resolve()
        assert path.is_relative_to(LEGACY.resolve()), "Metadata source escapes authorized legacy workspace"
        actual = path.read_bytes()
        expected = item["keccak256"]
        raw_hash = "0x" + keccak(actual).hex()
        lf_hash = "0x" + keccak(actual.replace(b"\r\n", b"\n")).hex()
        target = out / "source-snapshot" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(actual)
        sources.append({"path": name, "sha256": sha(actual), "metadataKeccak256": expected,
                        "match": "raw" if expected == raw_hash else "LF" if expected == lf_hash else None})

    refs = artifact["deployedBytecode"].get("immutableReferences", {})
    assert len(refs) == 1, "Expected exactly the tokenDecimals immutable declaration"
    for offset in next(iter(refs.values())):
        assert offset["length"] == 32, "Unexpected immutable encoding"
    template = bytes.fromhex(artifact["deployedBytecode"]["object"].removeprefix("0x"))
    records = []
    for label, address in TOKENS.items():
        code = bytes.fromhex(rpc("eth_getCode", [address, tag]).removeprefix("0x"))
        assert code, "Missing token contract"
        row = {"label": label, "address": address, "runtimeBytes": len(code),
               "runtimeKeccak256": "0x" + keccak(code).hex()}
        for signature, kind in [("decimals()", "uint8"), ("name()", "string"), ("symbol()", "string")]:
            data = "0x" + keccak(signature.encode())[:4].hex()
            returned = rpc("eth_call", [{"to": address, "data": data}, tag])
            row[signature[:-2]] = decode([kind], bytes.fromhex(returned[2:]))[0]
        patched = bytearray(template)
        for offset in next(iter(refs.values())):
            start = offset["start"]
            patched[start:start + 32] = int(row["decimals"]).to_bytes(32, "big")
        row["fullRuntimeMatchesArtifactWithObservedDecimals"] = bytes(patched) == code
        row["expectedDecimalsMatch"] = row["decimals"] == 6
        row["immutableReferences"] = refs
        (out / (label + ".runtime.hex")).write_text("0x" + code.hex() + "\n", encoding="ascii")
        records.append(row)
    assert rpc("eth_chainId", []) == "0x61"
    assert rpc("eth_getBlockByNumber", [tag, False])["hash"] == block["hash"], "Readback block hash changed"
    passed = all(x["match"] is not None for x in sources) and all(
        x["fullRuntimeMatchesArtifactWithObservedDecimals"] and x["expectedDecimalsMatch"] for x in records)
    result = {
        "observedAtUtc": datetime.now(timezone.utc).isoformat(),
        "status": "SCOPED_SOURCE_RUNTIME_MATCH" if passed else "UNRESOLVED_MATCH",
        "scope": "Existing testnet-only external token candidates; not ATP deployment or issuer endorsement",
        "chainId": 97, "blockNumber": int(tag, 16), "blockHash": block["hash"],
        "runnerSha256": sha(Path(__file__).read_bytes()), "artifactSha256": sha(artifact_raw),
        "compiler": metadata["compiler"], "settings": metadata["settings"],
        "sources": sources, "tokens": records,
        "limitations": [
            "No fresh compiler replay of this legacy artifact in this lane.",
            "Observed decimals patch is a conditional template match; constructor transactions and role histories are not reconstructed.",
            "Public faucet mocks have mint authority and no production issuer backing; only TESTNET use is intended.",
            "RPC provider correctness remains an assumption; block hash and chain were rechecked.",
        ],
    }
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "result": str(out / "result.json"), "tokens": records}, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
