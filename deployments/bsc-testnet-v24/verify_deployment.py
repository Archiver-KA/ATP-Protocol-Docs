"""Read-only v2.4 input preflight and finalized-block state readback.

No signer, secret file, broadcast, transaction submission, or environment mutation.
RPC credentials remain in BSC_TESTNET_RPC_URL and never enter the report/diagnostics.
State-readback success is not source-to-runtime or transaction provenance evidence.
"""

from __future__ import annotations

import argparse
import datetime as dt
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[2]
ZERO = "0x" + "0" * 40
ZERO_HASH = "0x" + "0" * 64
ADDRESS_RE = re.compile(r"0x[0-9a-fA-F]{40}\Z")
HASH_RE = re.compile(r"0x[0-9a-fA-F]{64}\Z")
ADDRESS_INPUTS = (
    "EXPECTED_DEPLOYER", "ATP_ADMIN", "ATP_GOVERNANCE", "ATP_PAUSER", "ATP_ISSUER",
    "ATP_EMERGENCY", "SIN_INITIAL_HOLDER", "ATP_COMPANY_TREASURY",
    "ATP_ECOSYSTEM_TREASURY", "ATP_DISPUTE_FEE_TREASURY", "ATP_USDT", "ATP_USDC",
    "ATP_SINERA_APPROVAL_AUTHORITY", "ATP_SINERA_EXECUTION_AUTHORITY",
    "ATP_CASE_AUTHORITY", "ATP_AWARD_MEMBER_1", "ATP_AWARD_MEMBER_2", "ATP_AWARD_MEMBER_3",
)
CONTRACT_AUTHORITIES = (
    "ATP_SINERA_APPROVAL_AUTHORITY", "ATP_SINERA_EXECUTION_AUTHORITY", "ATP_CASE_AUTHORITY",
)
MEMBERS = ("ATP_AWARD_MEMBER_1", "ATP_AWARD_MEMBER_2", "ATP_AWARD_MEMBER_3")
EXTERNAL_CONTRACTS = ("ATP_USDT", "ATP_USDC") + CONTRACT_AUTHORITIES
AUTHORITY_INPUTS = (
    "ATP_ADMIN", "ATP_GOVERNANCE", "ATP_PAUSER", "ATP_ISSUER", "ATP_EMERGENCY",
) + CONTRACT_AUTHORITIES + MEMBERS
MODULES = (
    "SIN", "IntentValidator", "ProtocolConfigRegistry", "AtomCore", "SettlementFeePolicy",
    "EscrowVault", "AssetRegistry", "DelegationManager", "ArbitrationCaseManager",
    "ArbitrationAwardAuthority", "SettlementEngine", "TimeExecutor", "ATPReceipt",
    "ATPMetadataRegistry", "SessionExecutorFactory", "SessionExecutor",
)
VERSIONED = tuple(m for m in MODULES if m not in ("SIN", "SessionExecutorFactory", "SessionExecutor"))
COMMITTEE_TYPE = (
    "ArbitrationAwardCommittee(address firstMember,address secondMember,address thirdMember,uint256 threshold)"
)
PROFILE_TYPE = (
    "AuthorityProfile(address sineraApprovalAuthority,address sineraExecutionAuthority,"
    "address caseAuthority,address awardAuthority,bytes32 awardCommitteeHash)"
)


class VerificationError(Exception):
    """Messages contain public check names only, never raw provider diagnostics."""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> dict:
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise VerificationError("Duplicate field in public JSON is not allowed.")
            result[key] = value
        return result

    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_pairs)
    except (OSError, ValueError):
        raise VerificationError("Cannot read the selected public JSON file.") from None
    if not isinstance(value, dict):
        raise VerificationError("Public JSON must contain an object.")
    return value


def address(value: object) -> bool:
    return isinstance(value, str) and ADDRESS_RE.fullmatch(value) is not None and value.lower() != ZERO


def hash32(value: object) -> bool:
    return isinstance(value, str) and HASH_RE.fullmatch(value) is not None and value.lower() != ZERO_HASH


def validate_inputs(document: dict) -> dict:
    if set(document) != {"schemaVersion", "protocolVersion", "inputs", "externalContracts"}:
        raise VerificationError("Public config must contain only the four documented top-level fields.")
    if document.get("schemaVersion") != 1 or document.get("protocolVersion") != "2.4.0":
        raise VerificationError("Expected public-config schema 1 / ATP 2.4.0.")
    inputs = document.get("inputs")
    expected = set(ADDRESS_INPUTS) | {"EXPECTED_CHAIN_ID", "SIN_INITIAL_SUPPLY"}
    if not isinstance(inputs, dict) or set(inputs) != expected:
        raise VerificationError("Public inputs must exactly match the template; secrets and retired fields are rejected.")
    unresolved = [name for name in ADDRESS_INPUTS if not address(inputs[name])]
    supply = inputs.get("SIN_INITIAL_SUPPLY")
    if not isinstance(supply, str) or not supply.isascii() or not supply.isdecimal() or not 0 < int(supply) < 2**256:
        unresolved.append("SIN_INITIAL_SUPPLY")
    if inputs.get("EXPECTED_CHAIN_ID") != "97":
        unresolved.append("EXPECTED_CHAIN_ID (must be string 97)")
    if unresolved:
        raise VerificationError("Missing or invalid public inputs: " + ", ".join(unresolved))
    result = {key: value.lower() if key in ADDRESS_INPUTS else value for key, value in inputs.items()}
    for group in (CONTRACT_AUTHORITIES, MEMBERS, ("ATP_USDT", "ATP_USDC")):
        if len({result[key] for key in group}) != len(group):
            raise VerificationError("Addresses must be distinct within: " + ", ".join(group))
    if any(result[key] == result["EXPECTED_DEPLOYER"] for key in AUTHORITY_INPUTS):
        raise VerificationError("Broadcaster must not retain any role, profile authority or award-member seat.")
    external = document.get("externalContracts")
    if not isinstance(external, dict) or set(external) != set(EXTERNAL_CONTRACTS):
        raise VerificationError("External contract review entries must exactly match the template.")
    for name, spec in external.items():
        fields = {"runtimeKeccak256", "decimals"} if name in ("ATP_USDT", "ATP_USDC") else {"runtimeKeccak256"}
        if not isinstance(spec, dict) or set(spec) != fields or not hash32(spec.get("runtimeKeccak256")):
            raise VerificationError("Missing reviewed external runtime hash: " + name)
        if "decimals" in spec and (type(spec["decimals"]) is not int or not 0 <= spec["decimals"] <= 255):
            raise VerificationError("Missing reviewed token decimals: " + name)
    # Fail if the production script evolves without updating this helper.
    source = (ROOT / "script/DeployATP.s.sol").read_text(encoding="utf-8")
    actual_names = set(re.findall(r'vm\.env(?:Address|Uint)\("([A-Z0-9_]+)"\)', source)) - {"DEPLOYER_PRIVATE_KEY"}
    if actual_names != expected:
        raise VerificationError("DeployATP environment interface changed; review and update this helper.")
    return result


def validate_manifest(document: dict) -> dict:
    fields = {"schemaVersion", "protocolVersion", "chainId", "deploymentFromBlock", "deploymentToBlock", "configId", "modules"}
    if set(document) != fields or document.get("schemaVersion") != 1 or document.get("protocolVersion") != "2.4.0" or document.get("chainId") != 97:
        raise VerificationError("Expected exact deployment-manifest schema 1 / ATP 2.4.0 / chain 97.")
    modules = document.get("modules")
    if not isinstance(modules, dict) or set(modules) != set(MODULES) or any(not address(value) for value in modules.values()):
        raise VerificationError("Deployment manifest requires all 16 current module addresses.")
    if len({value.lower() for value in modules.values()}) != len(MODULES):
        raise VerificationError("Fresh deployment module addresses must be distinct.")
    begin, end = document.get("deploymentFromBlock"), document.get("deploymentToBlock")
    if type(begin) is not int or type(end) is not int or begin <= 0 or end < begin:
        raise VerificationError("Deployment block interval is missing or invalid.")
    if not hash32(document.get("configId")):
        raise VerificationError("Deployment configId is missing or invalid.")
    return {**document, "modules": {k: v.lower() for k, v in modules.items()}, "configId": document["configId"].lower()}


@lru_cache(maxsize=4096)
def cast(*args: str) -> str:
    # Only pure local encoders/hashes are permitted; no wallet or network subcommands.
    if not args or args[0] not in {"calldata", "abi-encode", "keccak"}:
        raise VerificationError("Disallowed cast operation.")
    # Full Core runtime exceeds Windows' command-line limit. cast accepts exactly
    # the same hex/text data on stdin; never split or truncate bytecode for hashing.
    command = ["cast", *args]
    stdin = None
    if args[0] == "keccak":
        if len(args) != 2:
            raise VerificationError("Keccak requires exactly one data argument.")
        command, stdin = ["cast", "keccak"], args[1]
    try:
        result = subprocess.run(command, input=stdin, capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise VerificationError("Local cast encoder unavailable or timed out.") from None
    if result.returncode:
        raise VerificationError("Local cast encoding failed.")
    return result.stdout.strip().lower()


def word(value: int | str) -> str:
    return hex(value)[2:].zfill(64) if isinstance(value, int) else value.removeprefix("0x").zfill(64)


def hash_words(values: list[int | str]) -> str:
    return cast("keccak", "0x" + "".join(word(value) for value in values))


def decode(raw: str, kind: str):
    if not isinstance(raw, str) or not re.fullmatch(r"0x(?:[0-9a-fA-F]{2})*", raw):
        raise VerificationError("RPC returned invalid ABI bytes.")
    data = bytes.fromhex(raw[2:])
    if kind == "string":
        if len(data) < 64 or int.from_bytes(data[:32]) != 32:
            raise VerificationError("Invalid ABI string offset.")
        length = int.from_bytes(data[32:64])
        if len(data) != 64 + ((length + 31) // 32) * 32 or any(data[64 + length:]):
            raise VerificationError("Invalid ABI string length or padding.")
        try:
            return data[64:64 + length].decode("utf-8")
        except UnicodeDecodeError:
            raise VerificationError("Invalid ABI UTF-8 string.") from None
    if kind == "words":
        if not data or len(data) % 32:
            raise VerificationError("Invalid ABI tuple width.")
        return ["0x" + data[index:index + 32].hex() for index in range(0, len(data), 32)]
    if len(data) != 32:
        raise VerificationError("Invalid ABI scalar width.")
    numeric = int.from_bytes(data)
    if kind == "address":
        if numeric >= 2**160:
            raise VerificationError("Invalid ABI address padding.")
        return "0x" + data[-20:].hex()
    if kind == "bytes32":
        return "0x" + data.hex()
    if kind == "bool":
        if numeric not in (0, 1):
            raise VerificationError("Invalid ABI bool.")
        return bool(numeric)
    if kind == "uint":
        return numeric
    raise VerificationError("Unknown decoder.")


class Rpc:
    ALLOWED = {"eth_chainId", "eth_getBlockByNumber", "eth_getCode", "eth_getBalance", "eth_getTransactionCount", "eth_call"}

    def __init__(self):
        self._url = os.environ.get("BSC_TESTNET_RPC_URL", "")
        if not self._url.startswith(("https://", "http://")):
            raise VerificationError("Set BSC_TESTNET_RPC_URL in the process environment.")
        self.calls = 0

    def get(self, method: str, params: list):
        if method not in self.ALLOWED:
            raise VerificationError("Disallowed RPC method.")
        self.calls += 1
        request = urllib.request.Request(self._url, json.dumps({"jsonrpc": "2.0", "id": self.calls, "method": method, "params": params}).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.load(response)
        except (OSError, ValueError, urllib.error.URLError):
            raise VerificationError("Read-only RPC transport failed: " + method) from None
        if not isinstance(payload, dict) or "error" in payload or "result" not in payload or payload["result"] is None:
            raise VerificationError("Read-only RPC response failed: " + method)
        return payload["result"]

    def batch_calls(self, calls: list[tuple[dict, str]]) -> list[str]:
        """Read-only eth_call batch; response order is never trusted."""
        if not 1 <= len(calls) <= 100:
            raise VerificationError("Read batch size must be 1..100.")
        for tx, block in calls:
            if (set(tx) != {"to", "data"} or not address(tx["to"])
                    or not isinstance(tx["data"], str) or re.fullmatch(r"0x(?:[0-9a-fA-F]{2})*", tx["data"]) is None
                    or not isinstance(block, str) or re.fullmatch(r"0x[0-9a-fA-F]+", block) is None):
                raise VerificationError("Invalid pinned read-only batch request.")
        first = self.calls + 1
        self.calls += len(calls)
        requests = [{"jsonrpc": "2.0", "id": first + index, "method": "eth_call", "params": [tx, block]}
                    for index, (tx, block) in enumerate(calls)]
        request = urllib.request.Request(self._url, json.dumps(requests).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.load(response)
        except (OSError, ValueError, urllib.error.URLError):
            raise VerificationError("Read-only RPC batch transport failed.") from None
        if not isinstance(payload, list) or len(payload) != len(requests):
            raise VerificationError("Read-only RPC batch response count mismatch.")
        by_id = {}
        wanted = {row["id"] for row in requests}
        for row in payload:
            if (not isinstance(row, dict) or row.get("jsonrpc") != "2.0" or type(row.get("id")) is not int
                    or row["id"] not in wanted or row["id"] in by_id or "error" in row
                    or not isinstance(row.get("result"), str)
                    or re.fullmatch(r"0x(?:[0-9a-fA-F]{2})*", row["result"]) is None):
                raise VerificationError("Invalid, duplicate or failed read-only RPC batch item.")
            by_id[row["id"]] = row["result"]
        return [by_id[row["id"]] for row in requests]


class Checks:
    def __init__(self, rpc: Rpc, block: dict):
        self.rpc, self.block, self.rows = rpc, block, []

    def equal(self, name: str, actual, expected):
        self.rows.append({"check": name, "actual": actual, "expected": expected, "pass": actual == expected})

    def read(self, target: str, signature: str, kind: str, *args: str):
        data = cast("calldata", signature, *args)
        return decode(self.rpc.get("eth_call", [{"to": target, "data": data}, self.block["number"]]), kind)

    def call(self, name: str, target: str, signature: str, kind: str, expected, *args: str):
        self.equal(name, self.read(target, signature, kind, *args), expected)

    def code(self, name: str, target: str, expected_hash: str | None = None):
        raw = self.rpc.get("eth_getCode", [target, self.block["number"]])
        if not isinstance(raw, str) or not re.fullmatch(r"0x(?:[0-9a-fA-F]{2})*", raw):
            raise VerificationError("Invalid code response: " + name)
        self.equal(name + ".codePresent", len(raw) > 2, True)
        digest = cast("keccak", raw)
        if expected_hash:
            self.equal(name + ".reviewedRuntimeHash", digest, expected_hash.lower())
        return {"address": target, "runtimeBytes": (len(raw) - 2) // 2, "runtimeKeccak256": digest}


class BatchedChecks(Checks):
    """Queue independent expected-value reads, preserving ordinary check order."""
    def __init__(self, rpc: Rpc, block: dict, size: int):
        super().__init__(rpc, block)
        self.size, self.pending = size, []

    def call(self, name: str, target: str, signature: str, kind: str, expected, *args: str):
        data = cast("calldata", signature, *args)
        self.pending.append((len(self.rows), name, {"to": target, "data": data}, kind, expected))
        self.rows.append(None)

    def flush(self):
        for offset in range(0, len(self.pending), self.size):
            batch = self.pending[offset:offset + self.size]
            raw = self.rpc.batch_calls([(item[2], self.block["number"]) for item in batch])
            if len(raw) != len(batch):
                raise VerificationError("Read batch incomplete.")
            for (index, name, _, kind, expected), value in zip(batch, raw):
                actual = decode(value, kind)
                self.rows[index] = {"check": name, "actual": actual, "expected": expected, "pass": actual == expected}
        self.pending.clear()


def external_preflight(checks: Checks, inputs: dict, document: dict) -> dict:
    observed = {}
    for name in EXTERNAL_CONTRACTS:
        spec = document["externalContracts"][name]
        observed[name] = checks.code(name, inputs[name], spec["runtimeKeccak256"])
        if "decimals" in spec:
            checks.call(name + ".decimals", inputs[name], "decimals()", "uint", spec["decimals"])
    deployer = inputs["EXPECTED_DEPLOYER"]
    balance = int(checks.rpc.get("eth_getBalance", [deployer, checks.block["number"]]), 16)
    nonce = int(checks.rpc.get("eth_getTransactionCount", [deployer, checks.block["number"]]), 16)
    return {"externalContracts": observed, "deployerBalanceWei": str(balance), "deployerNonce": nonce}


def state_readback(checks: Checks, inputs: dict, manifest: dict) -> dict:
    m, config = manifest["modules"], manifest["configId"]
    code = {name: checks.code(name, target) for name, target in m.items()}
    for name in VERSIONED:
        checks.call(name + ".protocolVersion", m[name], "protocolVersion()", "string", "2.4.0")
    links = (
        ("ProtocolConfigRegistry", "atomCore()", "AtomCore"),
        ("AtomCore", "configRegistry()", "ProtocolConfigRegistry"),
        ("AtomCore", "intentValidator()", "IntentValidator"),
        ("SettlementFeePolicy", "escrowVault()", "EscrowVault"),
        ("SettlementFeePolicy", "sinToken()", "SIN"),
        ("SettlementEngine", "escrowVault()", "EscrowVault"),
        ("SettlementEngine", "assetRegistry()", "AssetRegistry"),
        ("SettlementEngine", "feePolicy()", "SettlementFeePolicy"),
        ("ArbitrationCaseManager", "awardAuthority()", "ArbitrationAwardAuthority"),
        ("ATPReceipt", "metadataRegistry()", "ATPMetadataRegistry"),
        ("SessionExecutorFactory", "core()", "AtomCore"),
        ("SessionExecutorFactory", "delegationManager()", "DelegationManager"),
        ("SessionExecutorFactory", "implementation()", "SessionExecutor"),
    ) + tuple((name, "atomCore()", "AtomCore") for name in (
        "SettlementEngine", "EscrowVault", "AssetRegistry", "DelegationManager",
        "ArbitrationCaseManager", "TimeExecutor", "ATPReceipt", "ATPMetadataRegistry",
    ))
    for module, signature, target in links:
        checks.call(module + "." + signature, m[module], signature, "address", m[target])
    checks.call("AtomCore.creationPaused", m["AtomCore"], "paused()", "bool", True)
    checks.call("registry.activeConfigId", m["ProtocolConfigRegistry"], "activeConfigId()", "bytes32", config)
    members = [inputs[key] for key in MEMBERS]
    award = m["ArbitrationAwardAuthority"]
    checks.call("award.threshold", award, "threshold()", "uint", 2)
    checks.call("award.memberCount", award, "memberCount()", "uint", 3)
    for index, member in enumerate(members):
        checks.call("award.memberAt." + str(index), award, "memberAt(uint256)", "address", member, str(index))
    committee = hash_words([cast("keccak", COMMITTEE_TYPE), *members, 2])
    checks.call("award.committeeHash", award, "committeeHash()", "bytes32", committee)
    acm = m["ArbitrationCaseManager"]
    checks.call("arbitration.committeeHash", acm, "awardCommitteeHash()", "bytes32", committee)
    for signature, key in zip(("sineraApprovalAuthority()", "sineraExecutionAuthority()", "caseAuthority()"), CONTRACT_AUTHORITIES):
        checks.call("arbitration." + signature, acm, signature, "address", inputs[key])
    profile = hash_words([cast("keccak", PROFILE_TYPE), *(inputs[key] for key in CONTRACT_AUTHORITIES), award, committee])
    checks.call("arbitration.authorityProfileHash", acm, "authorityProfileHash()", "bytes32", profile)
    module_config = ["0x" + word(m[name]) for name in ("EscrowVault", "AssetRegistry", "SettlementFeePolicy", "SettlementEngine", "DelegationManager", "ArbitrationCaseManager")]
    module_config += [profile, "0x" + word(1)]  # ConfigStatus.ACTIVE == 1.
    checks.call("registry.moduleConfig", m["ProtocolConfigRegistry"], "getConfig(bytes32)", "words", module_config, config)
    computed = hash_words([cast("keccak", "ATP_CONFIG_ID_V2_4"), 97, m["AtomCore"], *(m[name] for name in ("EscrowVault", "AssetRegistry", "SettlementFeePolicy", "SettlementEngine", "DelegationManager", "ArbitrationCaseManager")), profile])
    checks.equal("registry.configIdComputedLocally", config, computed)
    fee = m["SettlementFeePolicy"]
    for signature, key in (("companyTreasury()", "ATP_COMPANY_TREASURY"), ("ecosystemTreasury()", "ATP_ECOSYSTEM_TREASURY"), ("disputeFeeTreasury()", "ATP_DISPUTE_FEE_TREASURY")):
        checks.call("fees." + signature, fee, signature, "address", inputs[key])
    for constant, expected in (("SIN_TOTAL_FEE_BPS", 150), ("STABLECOIN_TOTAL_FEE_BPS", 250), ("DISPUTE_FEE_BPS", 1500), ("SELF_SETTLEMENT_FEE_BPS", 500)):
        checks.call("fees." + constant, fee, constant + "()", "uint", expected)
    for key in ("ATP_USDT", "ATP_USDC"):
        checks.call("fees.enabled." + key, fee, "tokenStatus(address)", "uint", 1, inputs[key])
    checks.call("SIN.name", m["SIN"], "name()", "string", "Sinera")
    checks.call("SIN.symbol", m["SIN"], "symbol()", "string", "SIN")
    checks.call("SIN.totalSupply", m["SIN"], "totalSupply()", "uint", int(inputs["SIN_INITIAL_SUPPLY"]))
    checks.call("SIN.initialHolderBalance", m["SIN"], "balanceOf(address)", "uint", int(inputs["SIN_INITIAL_SUPPLY"]), inputs["SIN_INITIAL_HOLDER"])
    checks.call("ATPReceipt.soulbound", m["ATPReceipt"], "SOULBOUND()", "bool", True)
    roles = {
        "ProtocolConfigRegistry": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "GOVERNANCE_ROLE": [inputs["ATP_GOVERNANCE"]], "PAUSER_ROLE": [inputs["ATP_PAUSER"]]},
        "SettlementFeePolicy": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "POLICY_ADMIN_ROLE": [inputs["ATP_GOVERNANCE"]], "TOKEN_GUARDIAN_ROLE": [inputs["ATP_PAUSER"]]},
        "EscrowVault": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "DEPOSITOR_ROLE": [m["AtomCore"]], "EMERGENCY_ROLE": [inputs["ATP_EMERGENCY"]], "SETTLER_ROLE": []},
        "AssetRegistry": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "ISSUER_ROLE": [inputs["ATP_ISSUER"]], "RESERVER_ROLE": [m["AtomCore"]], "SETTLER_ROLE": []},
        "DelegationManager": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "CONSUMER_ROLE": [m["AtomCore"]]},
        "SettlementEngine": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]]},
    }
    # Check all provided principals/modules, not merely deployer negatives. These are not an
    # exhaustive member enumeration: AccessControl is non-enumerable; event reconstruction is separate.
    principals = sorted(set(m.values()) | {inputs[key] for key in ADDRESS_INPUTS})
    for module, expected_roles in roles.items():
        for role, allowed in expected_roles.items():
            role_hash = ZERO_HASH if role == "DEFAULT_ADMIN_ROLE" else cast("keccak", role)
            parent = cast("keccak", "GOVERNANCE_ROLE") if module == "ProtocolConfigRegistry" and role == "PAUSER_ROLE" else ZERO_HASH
            checks.call(module + ".roleAdmin." + role, m[module], "getRoleAdmin(bytes32)", "bytes32", parent, role_hash)
            for principal in principals:
                checks.call(module + ".role." + role + "." + principal, m[module], "hasRole(bytes32,address)", "bool", principal in allowed, role_hash, principal)
    for module, signature in (
        ("AtomCore", "activeAtomsForConfig(bytes32)"),
        ("EscrowVault", "activeEscrowsForConfig(bytes32)"),
        ("EscrowVault", "activeFeeClaimsForConfig(bytes32)"),
        ("AssetRegistry", "activeLocksForConfig(bytes32)"),
    ):
        checks.call(module + ".emptyConfigUsage", m[module], signature, "uint", 0, config)
    return {"moduleCode": code, "committeeHash": committee, "authorityProfileHash": profile, "rolePrincipalsChecked": principals}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--manifest", type=Path, help="Enables post-deploy state readback; never discovers or deploys addresses.")
    parser.add_argument("--offline", action="store_true", help="Validate public schemas/source inputs only; no RPC or cast.")
    parser.add_argument("--block", type=int, help="Explicit block no later than the provider's finalized head; default finalized.")
    parser.add_argument("--batch-size", type=int, default=0, help="Optional independent eth_call batches (1..100); 0 preserves sequential reads.")
    parser.add_argument("--output", type=Path, required=True, help="New evidence file; existing files are never replaced.")
    args = parser.parse_args(argv)
    if not 0 <= args.batch_size <= 100:
        raise VerificationError("Batch size must be 0..100.")
    if args.output.exists():
        raise VerificationError("Evidence output already exists; choose a new filename.")
    public = load_json(args.inputs)
    inputs = validate_inputs(public)
    manifest = validate_manifest(load_json(args.manifest)) if args.manifest else None
    report = {
        "schemaVersion": 1, "protocolVersion": "2.4.0", "chainId": 97,
        "checkedAtUTC": dt.datetime.now(dt.timezone.utc).isoformat(),
        "scope": "OFFLINE_PUBLIC_INPUTS" if args.offline else "POST_DEPLOY_STATE_READBACK" if manifest else "EXTERNAL_PREFLIGHT",
        "inputSHA256": sha256(args.inputs), "toolSHA256": sha256(Path(__file__)),
        "deployScriptSHA256": sha256(ROOT / "script/DeployATP.s.sol"),
        "checks": [],
        "ethCallBatchSize": args.batch_size,
        "notEstablished": [
            "Private-key availability or signer/authority control and independence",
            "Source-to-runtime/constructor-input linkage and compiler reproduction",
            "Deployment receipts, nonce/transaction completeness and internal CREATE provenance",
            "Exhaustive role-event reconstruction or unknown role holders",
            "External authority proxy implementation, owners, threshold or upgrade policy",
            "Gas sufficiency, successful deployment simulation, formal proof, or canary/soak completion",
        ],
    }
    if manifest:
        report["manifestSHA256"] = sha256(args.manifest)
    if not args.offline:
        rpc = Rpc()
        if rpc.get("eth_chainId", []) != "0x61":
            raise VerificationError("RPC chain mismatch: expected 97.")
        finalized = rpc.get("eth_getBlockByNumber", ["finalized", False])
        finalized_number = int(finalized["number"], 16)
        if args.block is not None and (args.block < 0 or args.block > finalized_number):
            raise VerificationError("Explicit block must not exceed the provider's finalized head.")
        block = rpc.get("eth_getBlockByNumber", [hex(args.block), False]) if args.block is not None else finalized
        if manifest and int(block["number"], 16) < manifest["deploymentToBlock"]:
            raise VerificationError("Readback block precedes the deployment end block.")
        report["block"] = {key: block[key] for key in ("number", "hash", "timestamp")}
        report["finalizedHeadObserved"] = {key: finalized[key] for key in ("number", "hash")}
        checks = BatchedChecks(rpc, block, args.batch_size) if args.batch_size else Checks(rpc, block)
        report.update(external_preflight(checks, inputs, public))
        if not manifest:
            checks.equal("deployer.hasGasBalance", int(report["deployerBalanceWei"]) > 0, True)
        else:
            report.update(state_readback(checks, inputs, manifest))
        if isinstance(checks, BatchedChecks):
            checks.flush()
        current = rpc.get("eth_getBlockByNumber", [block["number"], False])
        checks.equal("pinnedBlockStillCanonical", current["hash"], block["hash"])
        checks.equal("chainStill97", rpc.get("eth_chainId", []), "0x61")
        report["checks"] = checks.rows
        report["rpcCalls"] = rpc.calls
    failures = sum(not row["pass"] for row in report["checks"])
    report["result"] = "FAIL" if failures else "PASS_WITHIN_STATED_SCOPE"
    report["failedChecks"] = failures
    # Exclusive creation is deliberate: historical reports cannot be silently overwritten.
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"scope": report["scope"], "result": report["result"], "checks": len(report["checks"]), "failedChecks": failures}))
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except VerificationError as error:
        print("Verification stopped: " + str(error), file=sys.stderr)
        sys.exit(2)
    except Exception:
        # Raw exceptions from networking/encoding may expose provider credentials or input data.
        print("Verification stopped: unexpected local error; no raw diagnostics were printed.", file=sys.stderr)
        sys.exit(2)
