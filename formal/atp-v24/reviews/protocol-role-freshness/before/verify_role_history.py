"""Read-only role-event reconstruction for a fresh, paused ATP v2.4 deployment.

No keys, signing, environment-file loading or broadcasts. Provider completeness
is an assumption; final state alone cannot establish that a log was not omitted.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import verify_deployment as base

EVENTS = {
    "grant": "RoleGranted(bytes32,address,address)",
    "revoke": "RoleRevoked(bytes32,address,address)",
    "admin": "RoleAdminChanged(bytes32,bytes32,bytes32)",
}


class HistoryRpc(base.Rpc):
    ALLOWED = base.Rpc.ALLOWED | {"eth_getLogs", "eth_getTransactionReceipt"}


class BoundCast:
    """One explicitly resolved local encoder; no PATH lookup or shared cache per call."""

    def __init__(self):
        selected = shutil.which("cast")
        if not selected or not Path(selected).is_file():
            raise base.VerificationError("Local cast encoder unavailable.")
        self.path = Path(selected).resolve()
        self.cache = {}
        first_hash = base.sha256(self.path)
        self.before = self.binding()
        if self.before["sha256"] != first_hash:
            raise base.VerificationError("Local cast changed while establishing its binding.")

    def _execute(self, args):
        # RPC credentials and signer/configuration environment values are not inherited.
        env = {key: value for key, value in os.environ.items() if key.upper() in {
            "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP",
            "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS"}}
        try:
            result = subprocess.run([str(self.path), *args], cwd=base.ROOT, env=env,
                                    capture_output=True, text=True, timeout=20, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise base.VerificationError("Bound local cast unavailable or timed out.") from None
        if result.returncode:
            raise base.VerificationError("Bound local cast invocation failed.")
        return result.stdout.strip()

    def binding(self):
        before = base.sha256(self.path)
        version = self._execute(("--version",))
        if not version or base.sha256(self.path) != before:
            raise base.VerificationError("Local cast changed during version binding.")
        return {"path": str(self.path), "sha256": before, "version": version}

    def __call__(self, *args):
        if not args or args[0] not in {"keccak", "calldata", "abi-encode"}:
            raise base.VerificationError("Disallowed bound cast operation.")
        if args not in self.cache:
            value = self._execute(args).lower()
            if re.fullmatch(r"0x(?:[0-9a-f]{2})+", value) is None or (args[0] == "keccak" and not base.hash32(value)):
                raise base.VerificationError("Bound cast returned invalid encoding.")
            self.cache[args] = value
        return self.cache[args]


class HistoryChecks(base.Checks):
    def __init__(self, rpc, block, encoder):
        super().__init__(rpc, block)
        self.encoder = encoder

    def read(self, target, signature, kind, *args):
        data = self.encoder("calldata", signature, *args)
        return base.decode(self.rpc.get("eth_call", [{"to": target, "data": data}, self.block["number"]]), kind)

    def code(self, name, target, expected_hash=None):
        raw = self.rpc.get("eth_getCode", [target, self.block["number"]])
        if not isinstance(raw, str) or re.fullmatch(r"0x(?:[0-9a-fA-F]{2})*", raw) is None:
            raise base.VerificationError("Invalid code response: " + name)
        self.equal(name + ".codePresent", len(raw) > 2, True)
        digest = self.encoder("keccak", raw)
        if expected_hash:
            self.equal(name + ".reviewedRuntimeHash", digest, expected_hash.lower())
        return {"address": target, "runtimeBytes": (len(raw) - 2) // 2, "runtimeKeccak256": digest}


def expected_roles(inputs, modules):
    return {
        "ProtocolConfigRegistry": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "GOVERNANCE_ROLE": [inputs["ATP_GOVERNANCE"]], "PAUSER_ROLE": [inputs["ATP_PAUSER"]]},
        "SettlementFeePolicy": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "POLICY_ADMIN_ROLE": [inputs["ATP_GOVERNANCE"]], "TOKEN_GUARDIAN_ROLE": [inputs["ATP_PAUSER"]]},
        "EscrowVault": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "DEPOSITOR_ROLE": [modules["AtomCore"]], "EMERGENCY_ROLE": [inputs["ATP_EMERGENCY"]], "SETTLER_ROLE": []},
        "AssetRegistry": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "ISSUER_ROLE": [inputs["ATP_ISSUER"]], "RESERVER_ROLE": [modules["AtomCore"]], "SETTLER_ROLE": []},
        "DelegationManager": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "CONSUMER_ROLE": [modules["AtomCore"]]},
        "SettlementEngine": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]]},
    }


def quantity(value):
    if not isinstance(value, str) or re.fullmatch(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)", value) is None:
        raise base.VerificationError("Invalid RPC quantity.")
    return int(value, 16)


def topic_address(value):
    if not isinstance(value, str) or re.fullmatch(r"0x0{24}[0-9a-fA-F]{40}", value) is None:
        raise base.VerificationError("Noncanonical role-event address.")
    return "0x" + value[-40:].lower()


def normalize_log(log, topics, targets, begin, end):
    if not isinstance(log, dict) or log.get("removed") is not False:
        raise base.VerificationError("Removed or malformed role event.")
    if not isinstance(log.get("address"), str):
        raise base.VerificationError("Malformed role-event address.")
    address = log["address"].lower()
    values = log.get("topics")
    if address not in targets or not isinstance(values, list) or len(values) != 4 or log.get("data") != "0x":
        raise base.VerificationError("Unexpected role-event address or layout.")
    if any(not isinstance(v, str) or base.HASH_RE.fullmatch(v) is None for v in values):
        raise base.VerificationError("Malformed role-event topics.")
    values = [v.lower() for v in values]
    if values[0] not in topics:
        raise base.VerificationError("Unexpected role-event signature.")
    number = quantity(log.get("blockNumber"))
    tx_index, log_index = quantity(log.get("transactionIndex")), quantity(log.get("logIndex"))
    if not begin <= number <= end or not base.hash32(log.get("blockHash")) or not base.hash32(log.get("transactionHash")):
        raise base.VerificationError("Invalid role-event provenance.")
    event = {"module": targets[address], "address": address, "kind": topics[values[0]],
             "role": values[1], "blockNumber": number, "blockHash": log["blockHash"].lower(),
             "transactionHash": log["transactionHash"].lower(), "transactionIndex": tx_index,
             "logIndex": log_index}
    if event["kind"] == "admin":
        event.update(previousAdmin=values[2], newAdmin=values[3])
    else:
        event.update(account=topic_address(values[2]), sender=topic_address(values[3]))
    return event


def reconstruct(events):
    members, admins, observed, seen, blocks, transactions = {}, {}, {}, set(), {}, {}
    transaction_slots, last_transaction_index = {}, {}
    # logIndex is block-global; its ordering must agree with transactionIndex.
    for event in sorted(events, key=lambda e: (e["blockNumber"], e["logIndex"])):
        location = (event["blockNumber"], event["logIndex"])
        if location in seen:
            raise base.VerificationError("Duplicate log location.")
        seen.add(location)
        block_hash = blocks.setdefault(event["blockNumber"], event["blockHash"])
        tx_location = transactions.setdefault(event["transactionHash"], (event["blockNumber"], event["transactionIndex"]))
        slot_hash = transaction_slots.setdefault((event["blockNumber"], event["transactionIndex"]), event["transactionHash"])
        if block_hash != event["blockHash"] or tx_location != (event["blockNumber"], event["transactionIndex"]) or slot_hash != event["transactionHash"]:
            raise base.VerificationError("Inconsistent role-event block/transaction identity.")
        previous_index = last_transaction_index.get(event["blockNumber"], -1)
        if event["transactionIndex"] < previous_index:
            raise base.VerificationError("Transaction index contradicts block-global log ordering.")
        last_transaction_index[event["blockNumber"]] = event["transactionIndex"]
        key = (event["module"], event["role"])
        holders = members.setdefault(key, set())
        current_admin = admins.setdefault(key, base.ZERO_HASH)
        if event["kind"] == "admin":
            if event["previousAdmin"] != current_admin:
                raise base.VerificationError("Role-admin history is discontinuous.")
            admins[key] = event["newAdmin"]
        else:
            account = event["account"]
            observed.setdefault(key, set()).add(account)
            if event["kind"] == "grant":
                if account in holders:
                    raise base.VerificationError("Duplicate grant without intervening revoke.")
                holders.add(account)
            elif event["kind"] == "revoke":
                if account not in holders:
                    raise base.VerificationError("Revoke without preceding grant.")
                holders.remove(account)
            else:
                raise base.VerificationError("Unknown role mutation.")
    return members, admins, observed


def validate_block(block, number=None):
    if not isinstance(block, dict) or not base.hash32(block.get("hash")):
        raise base.VerificationError("Malformed canonical block.")
    actual = quantity(block.get("number"))
    if number is not None and actual != number:
        raise base.VerificationError("Canonical block number mismatch.")
    return actual, block["hash"].lower()


def receipt_events(receipt, original, topics, targets, begin, end):
    """Bind the outer receipt and every receipt log to the queried transaction."""
    if not original or not isinstance(receipt, dict) or receipt.get("status") != "0x1":
        raise base.VerificationError("Role-event transaction receipt mismatch.")
    first = original[0]
    identity = (first["transactionHash"], first["blockNumber"], first["blockHash"], first["transactionIndex"])
    if any((row["transactionHash"], row["blockNumber"], row["blockHash"], row["transactionIndex"]) != identity for row in original):
        raise base.VerificationError("Original event transaction identity differs.")
    if not base.hash32(receipt.get("transactionHash")) or not base.hash32(receipt.get("blockHash")):
        raise base.VerificationError("Malformed receipt identity.")
    outer = (receipt["transactionHash"].lower(), quantity(receipt.get("blockNumber")),
             receipt["blockHash"].lower(), quantity(receipt.get("transactionIndex")))
    if outer != identity or not isinstance(receipt.get("logs"), list):
        raise base.VerificationError("Outer receipt block/transaction identity mismatch.")
    related, last_index = [], -1
    for log in receipt["logs"]:
        if not isinstance(log, dict) or not base.hash32(log.get("transactionHash")) or not base.hash32(log.get("blockHash")):
            raise base.VerificationError("Malformed receipt log identity.")
        inner = (log["transactionHash"].lower(), quantity(log.get("blockNumber")),
                 log["blockHash"].lower(), quantity(log.get("transactionIndex")))
        index = quantity(log.get("logIndex"))
        if inner != outer or index <= last_index or log.get("removed") is not False:
            raise base.VerificationError("Receipt log identity/order mismatch.")
        last_index = index
        address, values = log.get("address"), log.get("topics")
        if not isinstance(address, str) or base.ADDRESS_RE.fullmatch(address) is None or not isinstance(values, list):
            raise base.VerificationError("Malformed receipt log layout.")
        if any(not isinstance(value, str) or base.HASH_RE.fullmatch(value) is None for value in values):
            raise base.VerificationError("Malformed receipt log topics.")
        if address.lower() in targets and values and values[0].lower() in topics:
            related.append(normalize_log(log, topics, targets, begin, end))
    return related


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chunk-blocks", type=int, default=250)
    args = parser.parse_args(argv)
    if args.output.exists() or not 1 <= args.chunk_blocks <= 2000:
        raise base.VerificationError("Use a new output file and chunk size 1..2000.")
    bindings = {str(p): base.sha256(p) for p in (args.inputs, args.manifest, Path(__file__), Path(base.__file__), base.ROOT / "script/DeployATP.s.sol")}
    inputs = base.validate_inputs(base.load_json(args.inputs))
    manifest = base.validate_manifest(base.load_json(args.manifest))
    if {p: base.sha256(Path(p)) for p in bindings} != bindings:
        raise base.VerificationError("Inputs or helper changed during validation.")
    encoder = BoundCast()
    modules = manifest["modules"]
    names = expected_roles(inputs, modules)
    expected = {(module, base.ZERO_HASH if name == "DEFAULT_ADMIN_ROLE" else encoder("keccak", name)): set(holders)
                for module, roles in names.items() for name, holders in roles.items()}
    targets = {modules[name]: name for name in names}
    topics = {encoder("keccak", signature): kind for kind, signature in EVENTS.items()}
    rpc = HistoryRpc()
    if rpc.get("eth_chainId", []) != "0x61":
        raise base.VerificationError("RPC chain mismatch.")
    block = rpc.get("eth_getBlockByNumber", ["finalized", False])
    end, _ = validate_block(block)
    quantity(block.get("timestamp"))
    begin = manifest["deploymentFromBlock"]
    if end < manifest["deploymentToBlock"]:
        raise base.VerificationError("Finalized block precedes deployment or is invalid.")
    checks = HistoryChecks(rpc, block, encoder)
    checks.call("AtomCore.creationPaused", modules["AtomCore"], "paused()", "bool", True)
    for target, module in targets.items():
        checks.equal(module + ".absentBeforeDeployment", rpc.get("eth_getCode", [target, hex(begin - 1)]), "0x")
        checks.code(module, target)
    events, raw_logs = [], []
    for first in range(begin, end + 1, args.chunk_blocks):
        last = min(end, first + args.chunk_blocks - 1)
        found = rpc.get("eth_getLogs", [{"fromBlock": hex(first), "toBlock": hex(last), "address": list(targets), "topics": [list(topics)]}])
        if not isinstance(found, list):
            raise base.VerificationError("Invalid role-log response.")
        raw_logs.extend(found)
        events.extend(normalize_log(log, topics, targets, first, last) for log in found)
    members, admins, observed = reconstruct(events)
    # Cross-check events against full receipts and the canonical event-block hashes.
    for number, digest in sorted({(e["blockNumber"], e["blockHash"]) for e in events}):
        _, actual_hash = validate_block(rpc.get("eth_getBlockByNumber", [hex(number), False]), number)
        checks.equal("eventBlockCanonical." + str(number), actual_hash, digest)
    receipts = []
    for tx_hash in sorted({event["transactionHash"] for event in events}):
        receipt = rpc.get("eth_getTransactionReceipt", [tx_hash])
        original = [event for event in events if event["transactionHash"] == tx_hash]
        related = receipt_events(receipt, original, topics, targets, begin, end)
        receipts.append(receipt)
        checks.equal("receiptEvents." + tx_hash, sorted(related, key=lambda e: e["logIndex"]), sorted(original, key=lambda e: e["logIndex"]))
    rows = []
    pauser = encoder("keccak", "PAUSER_ROLE")
    for key in sorted(set(expected) | set(members)):
        module, role = key
        allowed, actual = expected.get(key, set()), members.get(key, set())
        parent = encoder("keccak", "GOVERNANCE_ROLE") if module == "ProtocolConfigRegistry" and role == pauser else base.ZERO_HASH
        checks.equal(module + ".knownRole." + role, key in expected, True)
        checks.equal(module + ".fullMembers." + role, sorted(actual), sorted(allowed))
        checks.equal(module + ".adminHistory." + role, admins.get(key, base.ZERO_HASH), parent)
        checks.call(module + ".adminState." + role, modules[module], "getRoleAdmin(bytes32)", "bytes32", parent, role)
        for account in sorted(observed.get(key, set()) | allowed | {inputs["EXPECTED_DEPLOYER"]}):
            checks.call(module + ".membershipState." + role + "." + account, modules[module], "hasRole(bytes32,address)", "bool", account in allowed, role, account)
        rows.append({"module": module, "role": role, "expectedMembers": sorted(allowed), "reconstructedMembers": sorted(actual), "observedAccounts": sorted(observed.get(key, set()))})
    _, current_hash = validate_block(rpc.get("eth_getBlockByNumber", [block["number"], False]), end)
    checks.equal("pinnedBlockStillCanonical", current_hash, block["hash"].lower())
    checks.equal("chainStill97", rpc.get("eth_chainId", []), "0x61")
    encoder_after = encoder.binding()
    checks.equal("boundCastUnchanged", encoder_after, encoder.before)
    checks.equal("inputsAndToolUnchanged", {p: base.sha256(Path(p)) for p in bindings}, bindings)
    failures = sum(not row["pass"] for row in checks.rows)
    report = {"status": "FAIL" if failures else "PASS_WITHIN_STATED_SCOPE", "protocolVersion": "2.4.0", "chainId": 97,
              "checkedAtUtc": datetime.now(timezone.utc).isoformat(), "bindings": bindings,
              "block": {key: block[key] for key in ("number", "hash", "timestamp")}, "fromBlock": begin,
              "roles": rows, "events": sorted(events, key=lambda e: (e["blockNumber"], e["logIndex"])),
              "rawLogs": raw_logs, "receipts": receipts, "checks": checks.rows, "rpcCalls": rpc.calls,
              "encoderBefore": encoder.before, "encoderAfter": encoder_after,
              "roleNamesAndExpectedMembers": names, "eventTopics": topics,
              "limitations": ["RPC provider must return complete truthful log, code, receipt and state data.",
                              "Requires separate exact runtime/source and constructor provenance; AccessControl event semantics are assumed.",
                              "Only the six ATP AccessControl modules are covered; external wallet control and token roles are separate.",
                              "The resolved cast encoder is hash/version bound before and after; this is not independent vendor provenance.",
                              "Does not establish controller independence, canaries, production approval or exploit freedom."]}
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"status": report["status"], "events": len(events), "failedChecks": failures}))
    return int(bool(failures))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except base.VerificationError as error:
        print(str(error))
        raise SystemExit(2) from None
