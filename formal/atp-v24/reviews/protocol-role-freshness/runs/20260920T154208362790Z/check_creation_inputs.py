"""Offline linkage of public driver CREATE rows to frozen compiler creation code.

No RPC, signer, compiler, secret loader or broadcast. Local cast is used only for
Keccak. Success describes supplied public evidence, not independent chain provenance.
"""
from __future__ import annotations
import argparse
import datetime as dt
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("atp_creation_runtime", HERE / "verify_runtime_linkage.py")
r = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(r)
v, need, Error = r.v, r.need, r.Error
ORDER = ("SIN", "IntentValidator", "ProtocolConfigRegistry", "AtomCore", "EscrowVault",
         "SettlementFeePolicy", "AssetRegistry", "DelegationManager", "ArbitrationAwardAuthority",
         "ArbitrationCaseManager", "SettlementEngine", "TimeExecutor", "ATPMetadataRegistry",
         "ATPReceipt", "SessionExecutorFactory")
SCRIPT_PINS = {
    "helpers": ("deployments/bsc-testnet-v24/support/DeployBscTestnetAuthorityWallets.s.sol",
                "2f80d5619b5ca080d52a7abe04d62e789d156ad61f84900184dc75ca1e4a4ef7"),
    "protocol": ("script/DeployATP.s.sol",
                 "3672e509d516668abc52ed4d6692e941422af5de9d7642b3125a1cba64c645ce"),
}
FACTORY_PIN = "657a1730217d8ebdef0963411dc36574f6262497718bd0ea73f1e0c9b28eafce"


def create_rlp(sender, nonce):
    need(v.address(sender) and type(nonce) is int and 0 <= nonce < 2**64,
         "CREATE sender/nonce is invalid (reviewed uint64 nonce domain).")
    integer = nonce.to_bytes((nonce.bit_length() + 7) // 8, "big")
    integer = integer if len(integer) == 1 and integer[0] < 128 else bytes([128 + len(integer)]) + integer
    payload = b"\x94" + bytes.fromhex(sender[2:]) + integer
    return bytes([192 + len(payload)]) + payload


def create_address(sender, nonce):
    digest = v.cast("keccak", "0x" + create_rlp(sender, nonce).hex())
    need(v.hash32(digest), "Local Keccak returned an invalid digest.")
    return "0x" + digest[-40:]


def constructor_spec(name, inputs, modules, broadcaster, owner=None):
    core = modules.get("AtomCore")
    if name == r.HELPER_CONTRACT:
        values = [owner]
    elif name == "SIN":
        return ["address", "uint256"], [inputs["SIN_INITIAL_HOLDER"], int(inputs["SIN_INITIAL_SUPPLY"])]
    elif name in ("IntentValidator", "SessionExecutor"):
        values = []
    elif name == "ProtocolConfigRegistry":
        values = [broadcaster, broadcaster]
    elif name == "AtomCore":
        values = [modules["ProtocolConfigRegistry"], modules["IntentValidator"]]
    elif name in ("EscrowVault", "AssetRegistry", "DelegationManager"):
        values = [broadcaster, core]
    elif name == "SettlementFeePolicy":
        values = [broadcaster, inputs["ATP_PAUSER"], modules["EscrowVault"], modules["SIN"],
                  inputs["ATP_COMPANY_TREASURY"], inputs["ATP_ECOSYSTEM_TREASURY"], inputs["ATP_DISPUTE_FEE_TREASURY"]]
    elif name == "ArbitrationAwardAuthority":
        values = [inputs[key] for key in v.MEMBERS]
    elif name == "ArbitrationCaseManager":
        values = [core, *[inputs[key] for key in v.CONTRACT_AUTHORITIES], modules["ArbitrationAwardAuthority"]]
    elif name == "SettlementEngine":
        values = [broadcaster, core, modules["EscrowVault"], modules["AssetRegistry"], modules["SettlementFeePolicy"]]
    elif name in ("TimeExecutor", "ATPMetadataRegistry"):
        values = [core]
    elif name == "ATPReceipt":
        values = [core, modules["ATPMetadataRegistry"]]
    elif name == "SessionExecutorFactory":
        values = [core, modules["DelegationManager"]]
    else:
        raise Error("Unreviewed constructor.")
    return ["address"] * len(values), values


def initcode(artifact, types, values):
    constructors = [entry for entry in artifact["abi"] if entry.get("type") == "constructor"]
    need(len(constructors) <= 1, "Ambiguous constructor ABI.")
    actual = constructors[0] if constructors else {"inputs": [], "stateMutability": "nonpayable"}
    need([item["type"] for item in actual["inputs"]] == types
         and actual["stateMutability"] == "nonpayable" and len(types) == len(values),
         "Compiler constructor ABI differs from the reviewed static signature.")
    arguments = b""
    for kind, value in zip(types, values):
        need((kind == "address" and v.address(value))
             or (kind == "uint256" and type(value) is int and 0 <= value < 2**256),
             "Invalid static constructor argument.")
        arguments += r.encoded_word(value)
    code = r.bytecode(artifact["bytecode"]["object"])
    need(bool(code), "Empty creation bytecode.")
    return code + arguments


def check_transactions(report, broadcaster, owner=None, inputs=None, manifest=None, address_fn=create_address):
    need(report.get("schemaVersion") == 1 and report.get("protocolVersion") == "2.4.0"
         and type(report.get("chainId")) is int and report["chainId"] == 97,
         "Expected public driver schema 1 / ATP 2.4.0 / chain 97.")
    stage = report.get("stage")
    need(stage in SCRIPT_PINS and (stage == "protocol") == (inputs is not None), "Driver stage/input mode mismatch.")
    statuses = {"SIMULATION_READY_FOR_REVIEW", "BROADCAST_RECEIPTS_CONFIRMED_READBACK_PENDING"}
    if stage == "helpers":
        statuses.add("HELPERS_FINALIZED_OWNER_READBACK_COMPLETE")
    need(report.get("status") in statuses,
         "Driver report is not a completed simulation/broadcast report.")
    need(v.address(broadcaster) and report.get("broadcaster", "").lower() == broadcaster.lower(),
         "Public broadcaster differs from the explicit expected broadcaster.")
    broadcaster = broadcaster.lower()
    if stage == "helpers":
        need(v.address(owner) and owner.lower() != broadcaster and report.get("owner", "").lower() == owner.lower(),
             "Public helper owner differs from explicit expected owner or equals broadcaster.")
    else:
        need(inputs["EXPECTED_DEPLOYER"] == broadcaster, "Protocol public inputs specify another broadcaster.")
    rows, preflight = report.get("transactions"), report.get("preflight", {})
    initial = preflight.get("nonce")
    need(type(initial) is int and 0 <= initial < 2**64 and isinstance(rows, list) and rows,
         "Missing transaction list or preflight nonce.")
    wanted = [r.HELPER_CONTRACT] * 3 if stage == "helpers" else list(ORDER)
    creations, created, modules = [], set(), {}
    for offset, tx in enumerate(rows):
        need(isinstance(tx, dict) and tx.get("kind") in ("CREATE", "CALL")
             and tx.get("from", "").lower() == broadcaster and type(tx.get("nonce")) is int
             and tx["nonce"] == initial + offset and tx["nonce"] < 2**64
             and tx.get("valueWei") == "0" and v.address(tx.get("address")),
             "Transaction sender, consecutive nonce, value or address is invalid.")
        need(isinstance(tx.get("input"), str) and tx["input"].startswith("0x") and bool(r.bytecode(tx["input"])),
             "Empty or malformed transaction input.")
        target = tx["address"].lower()
        if tx["kind"] == "CREATE":
            index = len(creations)
            need(index < len(wanted) and tx.get("contract") == wanted[index] and tx.get("to") is None,
                 "Unexpected CREATE order, count, contract or destination.")
            predicted = address_fn(broadcaster, tx["nonce"])
            need(target == predicted and target not in created and target != broadcaster,
                 "CREATE address differs from sender/nonce formula or is duplicated.")
            creations.append(tx)
            created.add(target)
            if stage == "protocol":
                modules[tx["contract"]] = target
        else:
            need(stage == "protocol" and target in created and tx.get("to", "").lower() == target,
                 "CALL target was not previously created in this protocol sequence.")
    need(len(creations) == len(wanted), "Missing outer CREATE transactions.")
    internal = None
    if stage == "protocol":
        predicted = address_fn(modules["SessionExecutorFactory"], 1)
        need(predicted not in created and predicted != broadcaster, "Internal implementation address collision.")
        modules["SessionExecutor"] = predicted
        if manifest is not None:
            need(modules == manifest["modules"], "Module manifest differs from CREATE address formulas.")
        internal = {"module": "SessionExecutor", "factory": modules["SessionExecutorFactory"], "nonce": 1,
                    "predictedAddress": predicted, "claim": "ADDRESS_FORMULA_ONLY_NO_INTERNAL_TRACE"}
    return creations, modules, internal


def verify(report, bundle, base, broadcaster, owner=None, inputs=None, manifest=None):
    stage = report.get("stage")
    need(stage in SCRIPT_PINS, "Unknown driver stage.")
    script, pin = SCRIPT_PINS[stage]
    need(v.sha256(r.ROOT / script) == pin, "Reviewed deployment script changed; remap constructor order/arguments.")
    r.validate_bundle(bundle, stage == "protocol")
    creations, modules, internal = check_transactions(report, broadcaster, owner, inputs, manifest)
    records, sources, files = {}, {}, {str((r.ROOT / script).resolve()): pin}
    checks = []
    names = [r.HELPER_CONTRACT] if stage == "helpers" else [*ORDER, "SessionExecutor"]
    for name in names:
        record = bundle["helper"] if stage == "helpers" else bundle["modules"][name]
        source = r.HELPER_SOURCE if stage == "helpers" else r.MODULE_SOURCES[name]
        _, _, _, bindings = r.load_artifact(record, base, name, source)
        for key, binding in bindings.items():
            need(key not in sources or sources[key] == binding, "Conflicting compiler source binding.")
            sources[key] = binding
            files[str((r.ROOT / key).resolve())] = binding["repositorySHA256"]
        for key in ("artifact", "buildInfo"):
            path = r.artifact_path(base, record[key])
            need(str(path) not in files or files[str(path)] == record[key + "SHA256"], "Conflicting frozen artifact binding.")
            files[str(path)] = record[key + "SHA256"]
        artifact = v.load_json(r.artifact_path(base, record["artifact"]))
        types, values = constructor_spec(name, inputs or {}, modules, broadcaster.lower(), owner)
        records[name] = (initcode(artifact, types, values), types, values)
    if stage == "protocol":
        need(v.sha256(r.ROOT / r.MODULE_SOURCES["SessionExecutorFactory"]) == FACTORY_PIN,
             "Factory source changed; internal nonce-1 formula requires review.")
    for index, tx in enumerate(creations):
        expected, types, values = records[tx["contract"]]
        need(r.bytecode(tx["input"]) == expected, "Complete CREATE input differs from artifact/constructor: " + tx["contract"])
        checks.append({"contract": tx["contract"], "helperRole": r.HELPER_ROLES[index] if stage == "helpers" else None,
                       "address": tx["address"].lower(), "nonce": tx["nonce"], "constructorTypes": types,
                       "constructorValues": values, "completeInputBytes": len(expected),
                       "completeInputSHA256": r.sha_bytes(expected), "pass": True})
    # All source/artifact bindings are read again, including cached build-info inputs.
    need(all(v.sha256(Path(path)) == digest for path, digest in files.items()), "Bound source/artifact changed during verification.")
    return {"outerCreates": checks, "internalCreation": internal, "modules": modules,
            "compilerSources": sources, "boundFiles": files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--broadcaster", required=True)
    parser.add_argument("--owner", help="Explicit expected helper owner; required for helper stage.")
    parser.add_argument("--inputs", type=Path, help="Reviewed public input document; required for protocol stage.")
    parser.add_argument("--manifest", type=Path, help="Optional completed protocol manifest for additional address equality.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {"schemaVersion": 1, "status": "FAILED", "timeUTC": dt.datetime.now(dt.timezone.utc).isoformat(),
              "notEstablished": ["Independent RPC/transaction/receipt provenance or finality",
                                 "Non-creation CALL calldata/state correctness",
                                 "Internal CREATE trace or execution success",
                                 "Live runtime equivalence (use verify_runtime_linkage.py separately)"]}
    # Fail records exist even if parsing/checking later fails; never overwrite prior evidence.
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
    try:
        need(args.manifest is None or args.inputs is not None, "Manifest requires protocol inputs.")
        paths = [args.report, args.artifacts, Path(__file__), HERE / "verify_runtime_linkage.py", HERE / "verify_deployment.py"]
        paths += [path for path in (args.inputs, args.manifest) if path is not None]
        encoder = r.BoundKeccak()
        result["pureKeccakToolBefore"] = encoder.before
        paths.append(encoder.path)
        before = {str(path.resolve()): v.sha256(path) for path in paths}
        result["inputToolBindingsBefore"] = before
        report, bundle = v.load_json(args.report), v.load_json(args.artifacts)
        inputs = v.validate_inputs(v.load_json(args.inputs)) if args.inputs else None
        manifest = v.validate_manifest(v.load_json(args.manifest)) if args.manifest else None
        with r.bound_keccak(encoder):
            result.update(verify(report, bundle, args.artifacts.resolve().parent, args.broadcaster, args.owner, inputs, manifest))
        after = {path: v.sha256(Path(path)) for path in before}
        result["inputToolBindingsAfter"] = after
        result["pureKeccakToolAfter"] = encoder.binding()
        need(before == after and result["pureKeccakToolAfter"] == encoder.before,
             "Input or pure hash tool changed during verification.")
        result.update(status="OFFLINE_COMPLETE_CREATE_INPUTS_PASS", stage=report["stage"],
                      driverStatus=report["status"], transactionCount=len(report["transactions"]))
    except Exception as error:
        result["error"] = str(error) if isinstance(error, Error) else "Public input/artifact processing failed: " + type(error).__name__
    finally:
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["status"])
    return 0 if result["status"] == "OFFLINE_COMPLETE_CREATE_INPUTS_PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
