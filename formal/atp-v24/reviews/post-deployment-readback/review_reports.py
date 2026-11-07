"""Offline consistency review of three public deployment readback reports.

Uses public EIP191 signature recovery, never signing or credentials. No RPC,
compiler, EVM or subprocess. Reassembled runtime bytes include all metadata.
"""
import ast
from collections import Counter
import datetime as dt
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import sys

from eth_account import Account
from eth_account.messages import encode_defunct
from eth_abi import encode
from eth_utils import keccak

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / "deployments/bsc-testnet-v24"
HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("readback_runtime_review", BASE / "verify_runtime_linkage.py")
r = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(r)
v = r.v
OWNER = "0x282be18838d7079c215f49749a9606d77e00888b"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def pure_hash(*args):
    require(len(args) == 2 and args[0] == "keccak", "Only pure Keccak allowed")
    value = args[1]
    return "0x" + (keccak(bytes.fromhex(value[2:])) if value.startswith("0x") else keccak(text=value)).hex()


def forbidden(*args, **kwargs):
    raise AssertionError("RPC forbidden in this review")


def run():
    files = [BASE / name for name in (
        "protocol-runtime-check-20260920-retry1.json", "protocol-state-check-20260920-batch1.json",
        "authority-control-20260920.json", "public-inputs.json", "deployment-manifest.json",
        "helper-manifest.json", "protocol-runtime-artifact-bundle.json", "verify_runtime_linkage.py",
        "verify_deployment.py", "check_authority_control.py")]
    old_state = ROOT / "formal/atp-v24/reviews/windows-bytecode-hash/stdin-only-verify_deployment.py"
    files += [old_state, ROOT / "script/DeployATP.s.sol", Path(__file__), Path(sys.executable)]
    before = {str(path): v.sha256(path) for path in files}
    runtime, state, authority, document, manifest, helpers, bundle = [v.load_json(path) for path in files[:7]]
    inputs = v.validate_inputs(document)
    manifest, helpers = v.validate_manifest(manifest), r.validate_helpers(helpers)
    bundle = r.validate_bundle(bundle, True)
    modules = manifest["modules"]
    require(runtime["status"] == "COMPLETE_RUNTIME_LINKAGE_PASS" and runtime["expectedRuntimeCount"] == 19, "runtime status/count")
    require(runtime["toolSHA256"] == v.sha256(BASE / "verify_runtime_linkage.py"), "runtime tool binding")
    require(runtime["stateHelperSHA256"] == v.sha256(old_state), "preserved runtime state-helper binding")
    require(state["toolSHA256"] == v.sha256(BASE / "verify_deployment.py"), "state tool binding")
    require(authority["toolSHA256"] == v.sha256(BASE / "check_authority_control.py"), "authority tool binding")
    for report, input_field, manifest_field in ((runtime, "publicInputsSHA256", "deploymentManifestSHA256"),
                                              (state, "inputSHA256", "manifestSHA256"),
                                              (authority, "inputsSHA256", "manifestSHA256")):
        require(report[input_field] == v.sha256(BASE / "public-inputs.json"), "public inputs binding")
        require(report[manifest_field] == v.sha256(BASE / "deployment-manifest.json"), "manifest binding")
        block = report["block"]
        require(v.hash32(block["hash"]) and r.quantity(block["number"]) >= manifest["deploymentToBlock"]
                and r.quantity(block["timestamp"]) > 0, "readback block covers deployment")
    require(runtime["helperManifestSHA256"] == v.sha256(BASE / "helper-manifest.json"), "helper binding")
    require(runtime["artifactBundleSHA256"] == v.sha256(BASE / "protocol-runtime-artifact-bundle.json"), "bundle binding")
    require(runtime["castTool"] == runtime["castToolAfter"], "runtime encoder before/after")
    require(v.sha256(Path(runtime["castTool"]["path"])) == runtime["castTool"]["sha256"], "runtime encoder binary")
    v.Rpc = forbidden
    with r.bound_keccak(pure_hash):
        rows, sources = r.assemble(bundle, BASE, helpers, inputs, manifest)
    require(sources == runtime["sourceBindings"], "all runtime source bindings")
    require(len(rows) == 19 and len({row["address"] for row in rows}) == 19, "nineteen distinct addresses")
    expected = [{**{key: value for key, value in row.items() if key != "expectedRuntime"},
                 "runtimeBytes": len(row["expectedRuntime"]),
                 "runtimeSHA256": hashlib.sha256(row["expectedRuntime"]).hexdigest()} for row in rows]
    require(expected == runtime["expectedRuntimes"], "complete recomputed runtime/immutable/artifact equality")
    require(runtime["runtimeChecks"] == [{"name": row["name"], "address": row["address"],
                                         "completeRuntimeMatches": True} for row in rows], "exact nineteen observed-match assertions")
    complete_code = []
    for row in rows:
        actual = state["moduleCode"][row["name"]] if row["name"] in modules else state["externalContracts"][v.CONTRACT_AUTHORITIES[r.HELPER_ROLES.index(row["name"])]]
        digest = "0x" + keccak(row["expectedRuntime"]).hex()
        require(actual == {"address": row["address"], "runtimeBytes": len(row["expectedRuntime"]),
                           "runtimeKeccak256": digest}, "cross-report full runtime hash: " + row["name"])
        complete_code.append({"name": row["name"], "address": row["address"], "bytes": len(row["expectedRuntime"]), "keccak256": digest})
    for name, binding in sources.items():
        before[str(r.source_file(name))] = binding["repositorySHA256"]
    for record in [bundle["helper"], *bundle["modules"].values()]:
        for kind in ("artifact", "buildInfo"):
            path = r.artifact_path(BASE, record[kind])
            require(v.sha256(path) == record[kind + "SHA256"], "artifact/build binding")
            before[str(path)] = record[kind + "SHA256"]

    checks = state["checks"]
    require(state["result"] == "PASS_WITHIN_STATED_SCOPE" and state["failedChecks"] == 0 and len(checks) == 505, "state result")
    require(all(row["pass"] is True and row["actual"] == row["expected"] for row in checks), "every state actual/expected pair")
    lookup = {row["check"]: row for row in checks}
    label_counts = Counter(row["check"] for row in checks)
    require(len(lookup) == 504 and {name: count for name, count in label_counts.items() if count > 1}
            == {"EscrowVault.emptyConfigUsage": 2}, "exact known duplicate-label shape")
    require([row for row in checks if row["check"] == "EscrowVault.emptyConfigUsage"]
            == [{"check": "EscrowVault.emptyConfigUsage", "actual": 0, "expected": 0, "pass": True}] * 2,
            "both separately emitted Vault usage checks are zero")
    wanted = {"AtomCore.creationPaused": True, "award.threshold": 2, "award.memberCount": 3,
              "registry.activeConfigId": manifest["configId"], "SIN.name": "Sinera", "SIN.symbol": "SIN",
              "SIN.totalSupply": int(inputs["SIN_INITIAL_SUPPLY"]), "SIN.initialHolderBalance": int(inputs["SIN_INITIAL_SUPPLY"]),
              "fees.SIN_TOTAL_FEE_BPS": 150, "fees.STABLECOIN_TOTAL_FEE_BPS": 250,
              "fees.DISPUTE_FEE_BPS": 1500, "fees.SELF_SETTLEMENT_FEE_BPS": 500, "ATPReceipt.soulbound": True,
              "fees.enabled.ATP_USDT": 1, "fees.enabled.ATP_USDC": 1}
    for signature, key in (("companyTreasury()", "ATP_COMPANY_TREASURY"), ("ecosystemTreasury()", "ATP_ECOSYSTEM_TREASURY"),
                           ("disputeFeeTreasury()", "ATP_DISPUTE_FEE_TREASURY")):
        wanted["fees." + signature] = inputs[key]
    members = [inputs[key] for key in v.MEMBERS]
    require(len(set(members)) == 3 and members == list(helpers["wallets"].values()), "exact distinct committee/profile helpers")
    for index, address in enumerate(members):
        wanted["award.memberAt." + str(index)] = address
    committee = "0x" + keccak(encode(["bytes32", "address", "address", "address", "uint256"],
                                    [keccak(text=v.COMMITTEE_TYPE), *members, 2])).hex()
    profile = "0x" + keccak(encode(["bytes32", "address", "address", "address", "address", "bytes32"],
                                  [keccak(text=v.PROFILE_TYPE), *members, modules["ArbitrationAwardAuthority"], bytes.fromhex(committee[2:])])).hex()
    wanted.update({"award.committeeHash": committee, "arbitration.committeeHash": committee, "arbitration.authorityProfileHash": profile})
    require(state["committeeHash"] == committee and state["authorityProfileHash"] == profile, "committee/profile local hashes")
    roles = {
        "ProtocolConfigRegistry": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "GOVERNANCE_ROLE": [inputs["ATP_GOVERNANCE"]], "PAUSER_ROLE": [inputs["ATP_PAUSER"]]},
        "SettlementFeePolicy": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "POLICY_ADMIN_ROLE": [inputs["ATP_GOVERNANCE"]], "TOKEN_GUARDIAN_ROLE": [inputs["ATP_PAUSER"]]},
        "EscrowVault": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "DEPOSITOR_ROLE": [modules["AtomCore"]], "EMERGENCY_ROLE": [inputs["ATP_EMERGENCY"]], "SETTLER_ROLE": []},
        "AssetRegistry": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "ISSUER_ROLE": [inputs["ATP_ISSUER"]], "RESERVER_ROLE": [modules["AtomCore"]], "SETTLER_ROLE": []},
        "DelegationManager": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]], "CONSUMER_ROLE": [modules["AtomCore"]]},
        "SettlementEngine": {"DEFAULT_ADMIN_ROLE": [inputs["ATP_ADMIN"]]},
    }
    principals = sorted(set(modules.values()) | {inputs[key] for key in v.ADDRESS_INPUTS})
    require(state["rolePrincipalsChecked"] == principals and len(principals) == 23, "selected role principals")
    role_count = 0
    for module, rolemap in roles.items():
        for role, allowed in rolemap.items():
            for principal in principals:
                wanted[module + ".role." + role + "." + principal] = principal in allowed
                role_count += 1
            wanted[module + ".roleAdmin." + role] = "0x" + (keccak(text="GOVERNANCE_ROLE").hex() if module == "ProtocolConfigRegistry" and role == "PAUSER_ROLE" else "00" * 32)
    for key, value in wanted.items():
        require(lookup[key]["actual"] == value, "selected expected value: " + key)

    require(authority["status"] == "OWNER_CONTROL_AND_READ_ONLY_AUTHORITY_CHECKS_PASS" and authority["chainId"] == 97,
            "authority report status/chain")
    for path, digest in authority["sourceBindings"].items():
        require(v.sha256(Path(path)) == digest, "authority source binding")
    message = authority["challengeMessage"]
    challenge = json.loads(message)
    require(message == json.dumps(challenge, sort_keys=True, separators=(",", ":")), "canonical diagnostic message")
    require(challenge["purpose"] == "ATP_TESTNET_AUTHORITY_CONTROL_DIAGNOSTIC_ONLY_V1"
            and challenge["warning"] == "Not a transaction, intent, settlement, dispute decision or arbitration award.", "diagnostic purpose")
    require(challenge["chainId"] == 97 and challenge["core"] == modules["AtomCore"]
            and challenge["blockHash"] == authority["block"]["hash"] and challenge["authorityWallets"] == members
            and challenge["owner"] == OWNER == helpers["owner"], "diagnostic identities")
    signature = bytes.fromhex(authority["signature"][2:])
    require(len(signature) == 65, "signature width")
    raw = message.encode("utf-8")
    digest = "0x" + keccak(b"\x19Ethereum Signed Message:\n" + str(len(raw)).encode("ascii") + raw).hex()
    require(digest == authority["messageDigest"], "independent EIP191 digest")
    recovered = Account.recover_message(encode_defunct(text=message), signature=signature).lower()
    require(recovered == OWNER, "public diagnostic recovers Seller")
    changed_recovered = Account.recover_message(encode_defunct(text=message + "changed"), signature=signature).lower()
    require(changed_recovered != OWNER, "changed diagnostic does not recover selected owner")
    names = ["core remains creation-paused"]
    for name in v.CONTRACT_AUTHORITIES:
        names.extend(name + suffix for suffix in (".runtime", ".owner", ".signedChallenge", ".emptySignatureRejected", ".ownerExecutionReadOnly"))
    names.extend(["two distinct controlled committee wallets", "duplicate committee seat rejected", "trailing zero byte rejected",
                  "canonical finalized block unchanged", "chain still97"])
    require(authority["checks"] == [{"check": name, "pass": True} for name in names] and len(names) == 21, "exact21 authority assertions")
    require(authority["transactionsSent"] == 0 and authority["effectiveControllers"] == 1, "one effective controller, zero reported tx")
    source = (BASE / "check_authority_control.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    methods = {node.args[0].value for node in ast.walk(tree) if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute) and node.func.attr == "get" and node.args
               and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)
               and node.args[0].value.startswith("eth_")}
    require(methods == {"eth_chainId", "eth_getBlockByNumber", "eth_getCode", "eth_call"}, "authority source RPC methods are read-only")
    require("Account.sign_transaction" not in source and "sendRawTransaction" not in source, "no transaction signing/submission source path")
    after = {path: v.sha256(Path(path)) for path in before}
    require(before == after, "review bindings unchanged")
    return {"status": "OFFLINE_THREE_REPORT_CONSISTENCY_PASS", "runtimeCount": 19, "compilerSourceCount": len(sources),
            "stateChecks": 505, "uniqueStateCheckLabels": 504,
            "labelFinding": "Two separate source getter calls activeEscrowsForConfig and activeFeeClaimsForConfig share EscrowVault.emptyConfigUsage; both report zero.",
            "selectedStateExpectations": len(wanted), "roleMembershipPredicates": role_count,
            "authorityReportedChecks": 21, "diagnosticRecoveredOwner": recovered, "diagnosticDigest": digest,
            "distinctHelperPair": members[:2], "effectiveControllers": 1, "reportedTransactionsSent": 0,
            "reportBlocks": {name: report["block"] for name, report in (("runtime", runtime), ("state", state), ("authority", authority))},
            "completeRuntimeHashes": complete_code, "bindingsBefore": before, "bindingsAfter": after,
            "packages": {name: importlib.metadata.version(name) for name in ("eth-account", "eth-abi", "eth-utils", "eth-keys")},
            "limits": ["No independent RPC or new onchain observation; report authenticity/finality remains original readers' evidence.",
                       "Authority eth_call reports store success flags, not raw return bytes; those outcomes were not independently replayed.",
                       "Zero submitted transactions is supported by bound read-only tool source/report, not independent network observation.",
                       "Role checks cover selected23 principals only; exhaustive role history is a separate gate.",
                       "No compiler rebuild, formal proof, live settlement/canary or three independent controllers."]}


if __name__ == "__main__":
    output = HERE / "result.json"
    report = {"status": "FAILED", "timeUTC": dt.datetime.now(dt.timezone.utc).isoformat()}
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream)
    try:
        report.update(run())
    except Exception as error:
        report["error"] = str(error) if isinstance(error, (AssertionError, r.Error)) else type(error).__name__
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report["status"])
    raise SystemExit(0 if report["status"] == "OFFLINE_THREE_REPORT_CONSISTENCY_PASS" else 1)
