"""Complete runtime linkage for three chain-97 helpers and optionally the sixteen ATP modules.

Preparation/offline mode reads only public JSON, frozen artifacts and current source files.
Online mode adds finalized-block read-only RPC. No signer, secret loader or broadcast path exists.
Complete bytecode is compared, including metadata; only reviewed compiler immutable slots are patched.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import datetime as dt
from functools import lru_cache
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPEC = importlib.util.spec_from_file_location("atp_state_verifier", HERE / "verify_deployment.py")
v = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v)
Error = v.VerificationError
HELPER_SOURCE = "deployments/bsc-testnet-v24/support/BscTestnetAuthorityWallet.sol"
HELPER_CONTRACT = "BscTestnetAuthorityWallet"
HELPER_ROLES = ("sineraApprovalAuthority", "sineraExecutionAuthority", "caseAuthority")
EIP_SOURCE = "lib/openzeppelin-contracts/contracts/utils/cryptography/EIP712.sol"
DOMAIN_TYPE = "EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"
# Reviewed constructor domains: SIN -> ERC20Permit("Sinera") -> EIP712("Sinera", "1");
# ACM -> EIP712(ATPConstants.EIP712_NAME, ATPConstants.EIP712_VERSION).
EIP712_DOMAINS = {"SIN": ("Sinera", "1"), "ArbitrationCaseManager": ("ATP", "2.4.0")}
MODULE_SOURCES = {
    "SIN": "src/token/SIN.sol",
    "IntentValidator": "src/core/IntentValidator.sol",
    "ProtocolConfigRegistry": "src/config/ProtocolConfigRegistry.sol",
    "AtomCore": "src/core/AtomCore.sol",
    "SettlementFeePolicy": "src/settlement/SettlementFeePolicy.sol",
    "EscrowVault": "src/settlement/EscrowVault.sol",
    "AssetRegistry": "src/asset/AssetRegistry.sol",
    "DelegationManager": "src/delegation/DelegationManager.sol",
    "ArbitrationCaseManager": "src/resolution/ArbitrationCaseManager.sol",
    "ArbitrationAwardAuthority": "src/resolution/ArbitrationAwardAuthority.sol",
    "SettlementEngine": "src/settlement/SettlementEngine.sol",
    "TimeExecutor": "src/automation/TimeExecutor.sol",
    "ATPReceipt": "src/receipt/ATPReceipt.sol",
    "ATPMetadataRegistry": "src/metadata/ATPMetadataRegistry.sol",
    "SessionExecutorFactory": "src/delegation/SessionExecutorFactory.sol",
    "SessionExecutor": "src/delegation/SessionExecutor.sol",
}
RECORD_FIELDS = {"artifact", "artifactSHA256", "buildInfo", "buildInfoSHA256"}
HEX_SHA = re.compile(r"[0-9a-f]{64}\Z")


def need(condition, message):
    if not condition:
        raise Error(message)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


class BoundKeccak:
    """One resolved and hash-bound local encoder, independent of later PATH changes."""

    def __init__(self):
        selected = shutil.which("cast")
        need(selected is not None and Path(selected).is_file(), "Local cast encoder is unavailable.")
        self.path = Path(selected).resolve()
        self.cache = {}
        first_hash = v.sha256(self.path)
        self.before = self.binding()
        need(self.before["sha256"] == first_hash, "Local hash encoder changed while establishing its binding.")

    def _execute(self, args):
        env = {key: value for key, value in os.environ.items() if key.upper() in {
            "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP",
            "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS"}}
        try:
            result = subprocess.run([str(self.path), *args], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=20, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise Error("Bound local hash encoder unavailable or timed out.") from None
        need(result.returncode == 0, "Bound local hash encoder failed.")
        return result.stdout.strip()

    def binding(self):
        before = v.sha256(self.path)
        version = self._execute(("--version",))
        need(bool(version) and v.sha256(self.path) == before,
             "Local hash encoder changed during version binding.")
        return {"path": str(self.path), "sha256": before, "version": version}

    def __call__(self, *args):
        need(len(args) == 2 and args[0] == "keccak" and isinstance(args[1], str),
             "Only local keccak encoding is permitted in runtime linkage.")
        need(v.sha256(self.path) == self.before["sha256"], "Bound local hash encoder changed before use.")
        if args not in self.cache:
            value = self._execute(args).lower()
            need(isinstance(value, str) and re.fullmatch(r"0x[0-9a-f]{64}", value) is not None,
                 "Bound local hash encoder returned invalid bytes32.")
            self.cache[args] = value
        need(v.sha256(self.path) == self.before["sha256"], "Bound local hash encoder changed during use.")
        return self.cache[args]


@contextmanager
def bound_keccak(encoder):
    original = v.cast
    if encoder is not None:
        v.cast = encoder
    try:
        yield
    finally:
        v.cast = original


def bytecode(value):
    need(isinstance(value, str) and re.fullmatch(r"(?:0x)?(?:[0-9a-fA-F]{2})*", value) is not None,
         "Invalid or unresolved bytecode.")
    return bytes.fromhex(value.removeprefix("0x"))


def canonical_source(name):
    if name.startswith("support/"):
        return "deployments/bsc-testnet-v24/" + name
    return name


def source_file(name):
    relative = Path(canonical_source(name))
    target = (ROOT / relative).resolve()
    need(not relative.is_absolute() and target.is_relative_to(ROOT.resolve()) and target.suffix == ".sol",
         "Compiler source escaped the expected workspace.")
    return target


def validate_helpers(document):
    fields = {"schemaVersion", "protocolVersion", "chainId", "deploymentFromBlock",
              "deploymentToBlock", "owner", "broadcaster", "wallets"}
    need(set(document) == fields and document["schemaVersion"] == 1
         and document["protocolVersion"] == "2.4.0" and document["chainId"] == 97,
         "Expected exact helper manifest schema 1 / ATP 2.4.0 / chain 97.")
    need(v.address(document["owner"]) and v.address(document["broadcaster"])
         and document["owner"].lower() != document["broadcaster"].lower(),
         "Helper owner and broadcaster must be nonzero and distinct.")
    wallets = document["wallets"]
    need(isinstance(wallets, dict) and set(wallets) == set(HELPER_ROLES)
         and all(v.address(x) for x in wallets.values()), "Expected all three helper addresses.")
    addresses = [x.lower() for x in wallets.values()]
    need(len(set(addresses)) == 3 and document["owner"].lower() not in addresses
         and document["broadcaster"].lower() not in addresses, "Helper addresses must be distinct contracts.")
    begin, end = document["deploymentFromBlock"], document["deploymentToBlock"]
    need(type(begin) is int and type(end) is int and 0 < begin <= end, "Invalid helper deployment interval.")
    return {**document, "owner": document["owner"].lower(), "broadcaster": document["broadcaster"].lower(),
            "wallets": {key: value.lower() for key, value in wallets.items()}}


def validate_bundle(document, protocol):
    need(set(document) == {"schemaVersion", "helper", "modules"} and document["schemaVersion"] == 1,
         "Expected exact compiler bundle schema 1.")
    modules = document["modules"]
    need(isinstance(modules, dict) and set(modules) in (set(), set(v.MODULES)),
         "Compiler bundle modules must be empty or contain all sixteen modules.")
    need(not protocol or set(modules) == set(v.MODULES), "Protocol mode requires all sixteen module artifacts.")
    for record in [document["helper"], *modules.values()]:
        need(isinstance(record, dict) and set(record) == RECORD_FIELDS, "Invalid artifact binding record.")
        need(all(isinstance(record[field], str) and HEX_SHA.fullmatch(record[field])
                 for field in ("artifactSHA256", "buildInfoSHA256")), "Expected lowercase artifact/build SHA256.")
        need(all(isinstance(record[field], str) and record[field] for field in ("artifact", "buildInfo")),
             "Missing artifact/build-info path.")
    return document


def artifact_path(base, value):
    path = (base / value).resolve()
    need(path.is_relative_to(ROOT.resolve()) and path.suffix == ".json" and path.is_file(),
         "Artifact/build-info must be an existing workspace JSON file.")
    return path


@lru_cache(maxsize=4)
def load_build(path_string, expected_sha):
    path = Path(path_string)
    need(v.sha256(path) == expected_sha, "Frozen build-info SHA256 differs.")
    build = v.load_json(path)
    need(isinstance(build.get("input"), dict) and isinstance(build.get("output"), dict),
         "Full compiler input/output build-info is required; header-only build-info is insufficient.")
    need(build.get("solcVersion") == "0.8.24", "Unexpected build-info compiler version.")
    settings = build["input"].get("settings", {})
    need(settings.get("optimizer") == {"enabled": True, "runs": 500} and settings.get("viaIR") is True
         and settings.get("evmVersion") == "cancun", "Unexpected frozen compiler settings.")
    metadata = settings.get("metadata", {})
    need(metadata.get("bytecodeHash") == "ipfs" and metadata.get("appendCBOR") is True,
         "Expected complete IPFS/CBOR compiler metadata.")
    need(not settings.get("libraries"), "External library linking is not reviewed in this lane.")
    bindings = {}
    for name, entry in build["input"].get("sources", {}).items():
        need(isinstance(entry, dict) and set(entry) == {"content"} and isinstance(entry["content"], str),
             "Compiler inputs must contain literal source content.")
        raw = source_file(name).read_bytes()
        content = entry["content"].encode("utf-8")
        need(raw == content or raw.replace(b"\r\n", b"\n") == content,
             "Frozen compiler input differs from current reviewed source: " + name)
        bindings[canonical_source(name)] = {"repositorySHA256": sha_bytes(raw),
                                         "compilerInputSHA256": sha_bytes(content),
                                         "CRLFNormalized": raw != content}
    need(bindings, "Compiler input sources are empty.")
    need(all(row.get("severity") != "error" for row in build["output"].get("errors", [])),
         "Frozen compiler output contains errors.")
    declarations = {}
    for source, info in build["output"].get("sources", {}).items():
        ast = info.get("ast")
        need(isinstance(ast, dict) and ast.get("nodeType") == "SourceUnit",
             "Full compiler source AST is required.")
        for contract in ast.get("nodes", []):
            if contract.get("nodeType") != "ContractDefinition":
                continue
            for node in contract.get("nodes", []):
                if node.get("nodeType") == "VariableDeclaration" and node.get("mutability") == "immutable":
                    need(node.get("stateVariable") is True, "Unexpected non-state immutable declaration.")
                    identifier = str(node["id"])
                    need(identifier not in declarations, "Duplicate immutable AST identifier.")
                    declarations[identifier] = {
                        "qualifiedName": canonical_source(source) + ":" + contract["name"] + "." + node["name"],
                        "type": node["typeDescriptions"]["typeString"],
                    }
    return build, declarations, bindings


def load_artifact(record, base, contract, reviewed_source):
    artifact_file = artifact_path(base, record["artifact"])
    build_file = artifact_path(base, record["buildInfo"])
    need(v.sha256(artifact_file) == record["artifactSHA256"], "Frozen artifact SHA256 differs.")
    artifact = v.load_json(artifact_file)
    build, declarations, bindings = load_build(str(build_file), record["buildInfoSHA256"])
    metadata = json.loads(artifact["rawMetadata"])
    need(metadata["compiler"]["version"] == "0.8.24+commit.e11b9ed9", "Unexpected artifact compiler commit.")
    targets = metadata["settings"]["compilationTarget"]
    need(len(targets) == 1, "Ambiguous artifact compilation target.")
    source, name = next(iter(targets.items()))
    need(name == contract and canonical_source(source) == reviewed_source, "Artifact target is not the reviewed contract.")
    compiled = build["output"]["contracts"][source][contract]
    need(json.loads(compiled["metadata"]) == metadata and compiled["abi"] == artifact["abi"],
         "Artifact ABI/metadata differ from compiler output.")
    for kind in ("bytecode", "deployedBytecode"):
        need(bytecode(compiled["evm"][kind]["object"]) == bytecode(artifact[kind]["object"]),
             "Artifact bytecode differs from compiler output.")
        need(not artifact[kind].get("linkReferences"), "Unreviewed external bytecode links.")
    references = artifact["deployedBytecode"].get("immutableReferences", {})
    need(references == compiled["evm"]["deployedBytecode"].get("immutableReferences", {}),
         "Artifact immutable references differ from compiler output.")
    need(all(canonical_source(source) in bindings for source in metadata["sources"]),
         "Artifact references an unbound compiler input.")
    return bytecode(artifact["deployedBytecode"]["object"]), references, declarations, bindings


def encoded_word(value):
    if type(value) is int:
        need(0 <= value < 2**256, "Immutable integer outside uint256.")
        return value.to_bytes(32, "big")
    need(isinstance(value, str) and re.fullmatch(r"0x[0-9a-fA-F]{40}|0x[0-9a-fA-F]{64}", value) is not None,
         "Immutable must be a canonical address or bytes32.")
    return bytes.fromhex(value[2:].zfill(64))


def short_string(value):
    raw = value.encode("utf-8")
    need(len(raw) < 32, "EIP712 name/version no longer fits reviewed ShortString encoding.")
    return "0x" + (raw.ljust(31, b"\0") + bytes([len(raw)])).hex()


def expected_immutables(module, inputs, modules, helper_owner=None):
    if module == HELPER_CONTRACT:
        return {HELPER_SOURCE + ":" + module + ".owner": helper_owner}
    source = MODULE_SOURCES[module]
    values = {}
    if module in ("EscrowVault", "AssetRegistry", "DelegationManager", "TimeExecutor",
                  "ATPMetadataRegistry", "ATPReceipt", "SettlementEngine", "ArbitrationCaseManager"):
        values["atomCore"] = modules["AtomCore"]
    if module == "AtomCore":
        values.update(configRegistry=modules["ProtocolConfigRegistry"], intentValidator=modules["IntentValidator"])
    elif module == "SettlementFeePolicy":
        values.update(escrowVault=modules["EscrowVault"], sinToken=modules["SIN"],
                      companyTreasury=inputs["ATP_COMPANY_TREASURY"],
                      ecosystemTreasury=inputs["ATP_ECOSYSTEM_TREASURY"],
                      disputeFeeTreasury=inputs["ATP_DISPUTE_FEE_TREASURY"])
    elif module == "SettlementEngine":
        values.update(escrowVault=modules["EscrowVault"], assetRegistry=modules["AssetRegistry"],
                      feePolicy=modules["SettlementFeePolicy"])
    elif module == "ATPReceipt":
        values["metadataRegistry"] = modules["ATPMetadataRegistry"]
    elif module == "SessionExecutorFactory":
        values.update(core=modules["AtomCore"], delegationManager=modules["DelegationManager"],
                      implementation=modules["SessionExecutor"])
    if module in ("ArbitrationAwardAuthority", "ArbitrationCaseManager"):
        members = [inputs[key] for key in v.MEMBERS]
        committee = v.hash_words([v.cast("keccak", v.COMMITTEE_TYPE), *members, 2])
        if module == "ArbitrationAwardAuthority":
            values.update(_firstMember=members[0], _secondMember=members[1], _thirdMember=members[2],
                          committeeHash=committee)
        else:
            values.update(sineraApprovalAuthority=inputs[v.CONTRACT_AUTHORITIES[0]],
                          sineraExecutionAuthority=inputs[v.CONTRACT_AUTHORITIES[1]],
                          caseAuthority=inputs[v.CONTRACT_AUTHORITIES[2]],
                          awardAuthority=modules["ArbitrationAwardAuthority"], awardCommitteeHash=committee,
                          authorityProfileHash=v.hash_words([v.cast("keccak", v.PROFILE_TYPE),
                              *(inputs[key] for key in v.CONTRACT_AUTHORITIES),
                              modules["ArbitrationAwardAuthority"], committee]))
    qualified = {source + ":" + module + "." + name: value for name, value in values.items()}
    if module in EIP712_DOMAINS:
        domain_name, domain_version = EIP712_DOMAINS[module]
        name_hash, version_hash = v.cast("keccak", domain_name), v.cast("keccak", domain_version)
        domain = v.hash_words([v.cast("keccak", DOMAIN_TYPE), name_hash, version_hash, 97, modules[module]])
        inherited = {"_cachedDomainSeparator": domain, "_cachedChainId": 97,
                     "_cachedThis": modules[module], "_hashedName": name_hash, "_hashedVersion": version_hash,
                     "_name": short_string(domain_name), "_version": short_string(domain_version)}
        qualified.update({EIP_SOURCE + ":EIP712." + name: value for name, value in inherited.items()})
    return qualified


def patch_runtime(template, references, declarations, expected):
    need(len(template) > 2, "Runtime template is empty.")
    metadata_length = int.from_bytes(template[-2:], "big")
    metadata_start = len(template) - 2 - metadata_length
    need(0 < metadata_length and metadata_start > 0, "Missing or malformed complete CBOR metadata tail.")
    patched, occupied, rows = bytearray(template), set(), []
    for identifier, offsets in references.items():
        need(identifier in declarations, "Immutable reference has no AST declaration.")
        declaration = declarations[identifier]
        key = declaration["qualifiedName"]
        need(key in expected, "Unreviewed immutable declaration: " + key)
        value = encoded_word(expected[key])
        need(isinstance(offsets, list) and offsets, "Empty immutable-reference list.")
        for offset in offsets:
            need(set(offset) == {"start", "length"} and type(offset["start"]) is int
                 and offset["length"] == 32 and 0 <= offset["start"] <= metadata_start - 32,
                 "Immutable offset outside reviewed 32-byte code range.")
            start = offset["start"]
            positions = set(range(start, start + 32))
            need(not occupied.intersection(positions), "Overlapping immutable references.")
            need(template[start:start + 32] == bytes(32), "Immutable template slot is not zero-filled.")
            occupied.update(positions)
            patched[start:start + 32] = value
        rows.append({"astId": identifier, **declaration, "value": "0x" + value.hex(), "offsets": offsets})
    return bytes(patched), rows


def require_runtime(expected, observed):
    actual = bytecode(observed)
    need(actual == expected, "Complete runtime bytecode mismatch (including immutables and CBOR metadata).")


def assemble(bundle, base, helpers, inputs=None, manifest=None):
    rows, sources = [], {}
    template, refs, declarations, bindings = load_artifact(bundle["helper"], base, HELPER_CONTRACT, HELPER_SOURCE)
    runtime, patches = patch_runtime(template, refs, declarations,
                                     expected_immutables(HELPER_CONTRACT, {}, {}, helpers["owner"]))
    sources.update(bindings)
    for role in HELPER_ROLES:
        rows.append({"name": role, "address": helpers["wallets"][role], "expectedRuntime": runtime,
                     "immutables": patches, "artifactBinding": bundle["helper"]})
    if manifest is not None:
        modules = manifest["modules"]
        need(inputs["EXPECTED_DEPLOYER"] == helpers["broadcaster"], "Helper/protocol broadcaster mismatch.")
        for role, key in zip(HELPER_ROLES, v.CONTRACT_AUTHORITIES):
            need(inputs[key] == helpers["wallets"][role], "Public authority address differs from helper manifest.")
        need([inputs[key] for key in v.MEMBERS] == [helpers["wallets"][role] for role in HELPER_ROLES],
             "This temporary testnet lane expects the same three helper committee seats.")
        need(not set(modules.values()).intersection(helpers["wallets"].values()), "Module/helper address collision.")
        for module in v.MODULES:
            template, refs, declarations, bindings = load_artifact(bundle["modules"][module], base, module, MODULE_SOURCES[module])
            runtime, patches = patch_runtime(template, refs, declarations, expected_immutables(module, inputs, modules))
            for name, binding in bindings.items():
                need(name not in sources or sources[name] == binding, "Compiler builds disagree on source content.")
                sources[name] = binding
            rows.append({"name": module, "address": modules[module], "expectedRuntime": runtime,
                         "immutables": patches, "artifactBinding": bundle["modules"][module]})
    return rows, sources


def quantity(value):
    need(isinstance(value, str) and re.fullmatch(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)", value) is not None,
         "Invalid canonical RPC quantity.")
    result = int(value, 16)
    need(result < 2**256, "RPC quantity exceeds uint256.")
    return result


def checked_block(rpc, tag):
    need(tag == "finalized" or isinstance(tag, str) and tag.startswith("0x"),
         "Unexpected runtime block selector.")
    block = rpc.get("eth_getBlockByNumber", [tag, False])
    need(isinstance(block, dict) and v.hash32(block.get("hash")), "Invalid pinned block hash.")
    number, timestamp = quantity(block.get("number")), quantity(block.get("timestamp"))
    need(tag == "finalized" or number == quantity(tag), "Pinned block number differs from requested height.")
    return {"number": hex(number), "hash": block["hash"].lower(), "timestamp": hex(timestamp)}


def verify_finalized(rpc, rows, minimum_block, requested_block=None):
    need(rpc.get("eth_chainId", []) == "0x61", "RPC chain mismatch: expected 97.")
    need(type(minimum_block) is int and minimum_block > 0, "Invalid minimum deployment block.")
    finalized = checked_block(rpc, "finalized")
    latest = quantity(finalized["number"])
    target = latest if requested_block is None else requested_block
    need(type(target) is int and minimum_block <= target <= latest, "Runtime block must cover deployment and be finalized.")
    block = finalized if target == latest else checked_block(rpc, hex(target))
    observed = []
    for row in rows:
        code = rpc.get("eth_getCode", [row["address"], block["number"]])
        require_runtime(row["expectedRuntime"], code)
        observed.append({"name": row["name"], "address": row["address"], "completeRuntimeMatches": True})
    again = checked_block(rpc, block["number"])
    need(again == block, "Pinned runtime block changed.")
    if target != latest:
        need(checked_block(rpc, finalized["number"]) == finalized, "Observed finalized block changed.")
    need(rpc.get("eth_chainId", []) == "0x61", "Runtime RPC chain changed.")
    return {"block": {key: block[key] for key in ("number", "hash", "timestamp")},
            "finalizedHeadObserved": {key: finalized[key] for key in ("number", "hash")},
            "runtimeChecks": observed, "rpcCalls": rpc.calls}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helpers", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--offline", action="store_true", help="Build expected runtimes only; no RPC. Protocol mode may use local cast hashes.")
    parser.add_argument("--block", type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    need((args.inputs is None) == (args.manifest is None), "Protocol mode needs both public inputs and deployment manifest.")
    need(not args.output.exists(), "Evidence output exists; choose a fresh filename.")
    report = {"schemaVersion": 1, "status": "INCOMPLETE_OR_FAILED",
              "checkedAtUTC": dt.datetime.now(dt.timezone.utc).isoformat(),
              "scope": "OFFLINE_EXPECTED_RUNTIME_ONLY" if args.offline else "FINALIZED_COMPLETE_RUNTIME_LINKAGE",
              "toolSHA256": v.sha256(Path(__file__)), "stateHelperSHA256": v.sha256(HERE / "verify_deployment.py"),
              "limitations": ["No compiler rebuild or compiler correctness proof.",
                             "No constructor transaction-input/internal-CREATE provenance or storage initialization proof.",
                             "No signer access/control/independence, role-event completeness, canary or soak proof."]}
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    try:
        public_paths = [args.helpers, args.artifacts] + ([args.inputs, args.manifest] if args.manifest else [])
        public_hashes = {str(path.resolve()): v.sha256(path) for path in public_paths}
        encoder = BoundKeccak() if args.manifest else None
        if encoder is not None:
            report["castTool"] = encoder.before
        helpers = validate_helpers(v.load_json(args.helpers))
        bundle = validate_bundle(v.load_json(args.artifacts), args.manifest is not None)
        inputs = v.validate_inputs(v.load_json(args.inputs)) if args.inputs else None
        manifest = v.validate_manifest(v.load_json(args.manifest)) if args.manifest else None
        with bound_keccak(encoder):
            rows, sources = assemble(bundle, args.artifacts.resolve().parent, helpers, inputs, manifest)
        report.update(helperManifestSHA256=public_hashes[str(args.helpers.resolve())],
                      artifactBundleSHA256=public_hashes[str(args.artifacts.resolve())],
                      sourceBindings=sources, expectedRuntimeCount=len(rows),
                      expectedRuntimes=[{**{key: value for key, value in row.items() if key != "expectedRuntime"},
                          "runtimeBytes": len(row["expectedRuntime"]), "runtimeSHA256": sha_bytes(row["expectedRuntime"])}
                          for row in rows])
        if manifest is not None:
            report.update(publicInputsSHA256=v.sha256(args.inputs), deploymentManifestSHA256=v.sha256(args.manifest))
        if not args.offline:
            minimum = max(helpers["deploymentToBlock"], manifest["deploymentToBlock"] if manifest else 0)
            report.update(verify_finalized(v.Rpc(), rows, minimum, args.block))
        # Fail if artifacts or sources changed after readback. Build cache is not a second read.
        for record in [bundle["helper"], *(bundle["modules"].values() if manifest else [])]:
            need(v.sha256(artifact_path(args.artifacts.resolve().parent, record["artifact"])) == record["artifactSHA256"]
                 and v.sha256(artifact_path(args.artifacts.resolve().parent, record["buildInfo"])) == record["buildInfoSHA256"],
                 "Artifact/build changed during verification.")
        for name, binding in sources.items():
            need(v.sha256(source_file(name)) == binding["repositorySHA256"], "Source changed during verification.")
        for path, expected in public_hashes.items():
            need(v.sha256(Path(path)) == expected, "Public verification input changed during verification.")
        need(v.sha256(Path(__file__)) == report["toolSHA256"]
             and v.sha256(HERE / "verify_deployment.py") == report["stateHelperSHA256"],
             "Verification source changed during verification.")
        if encoder is not None:
            report["castToolAfter"] = encoder.binding()
            need(report["castToolAfter"] == report["castTool"], "Local hash encoder changed during verification.")
        report["status"] = "OFFLINE_EXPECTED_RUNTIME_PREPARED" if args.offline else "COMPLETE_RUNTIME_LINKAGE_PASS"
    except Error as error:
        report["error"] = str(error)
    except Exception:
        report["error"] = "Unexpected local verification error; raw diagnostics suppressed."
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"status": report["status"], "expectedRuntimeCount": report.get("expectedRuntimeCount", 0),
                      "output": str(args.output)}))
    return 0 if report["status"] in ("OFFLINE_EXPECTED_RUNTIME_PREPARED", "COMPLETE_RUNTIME_LINKAGE_PASS") else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Error as error:
        print("Runtime verification stopped: " + str(error), file=sys.stderr)
        raise SystemExit(2)
