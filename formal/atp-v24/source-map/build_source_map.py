"""F24-0: deterministic source/ABI navigation; no compiler or prover is run.

Use a Python environment with eth-hash[pycryptodome] (the existing Slither venv
works). A new baseline is an explicit, reviewable freeze operation. --write and
--check never update it. All output stays in this script's directory.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys

from eth_hash.auto import keccak
import mapping_policy as policy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MANIFEST = "audit/results/v2.4-ra-2026-09-18-verification.json"
INVENTORY = "formal/atp-v24/inventory-2026-09-18.json"
BUILD_INFO = ".audit-tools/v24-static-out/build-info/c82cd3bd85bcfd59.json"
COMPILER_INPUT = "audit/results/v2.4-ra-2026-09-18-solc-input-c82cd3bd85bcfd59.json"
HISTORY = "formal/atp-candidate/manifest/property-catalog.yaml"
OLD_MUTATORS = "formal/atp-candidate/refinement/entrypoints.csv"
DOCS = [policy.SPEC, policy.STAGE, "docs/CONFORMANCE_MATRIX.md"]
BASELINE = HERE / "baseline.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def obj_hash(value):
    return sha(encoded(value))


def path_for(relative):
    path = (ROOT / relative).resolve()
    require(path.is_relative_to(ROOT), f"Path outside workspace: {relative}")
    return path


def read_json(relative):
    return json.loads(path_for(relative).read_text(encoding="utf-8-sig"))


def record(relative):
    raw = path_for(relative).read_bytes()
    return {"path": relative, "sha256": sha(raw), "bytes": len(raw)}


def canonical_type(param):
    typ = param["type"]
    if typ.startswith("tuple"):
        require("components" in param, "Tuple ABI lacks components")
        return "(" + ",".join(canonical_type(x) for x in param["components"]) + ")" + typ[5:]
    require("components" not in param, "Non-tuple ABI unexpectedly has components")
    return typ


def signature(entry):
    return entry.get("name", entry["type"]) + "(" + ",".join(canonical_type(x) for x in entry.get("inputs", [])) + ")"


def selector(text):
    return keccak(text.encode("utf-8")).hex()[:8]


def functions(abi):
    return {signature(e): selector(signature(e)) for e in abi if e["type"] == "function"}


def normalized_abi(abi):
    normalized = json.loads(json.dumps(abi))
    for entry in normalized:
        # Solidity metadata omits empty returns; Foundry emits outputs: [].
        if entry["type"] == "function":
            entry.setdefault("outputs", [])
    return sorted(normalized, key=lambda e: (e["type"], signature(e)))


def check_artifact(artifact, compiler_contract, name):
    require(artifact["abi"] == compiler_contract["abi"], f"Static/production ABI mismatch: {name}")
    methods = functions(artifact["abi"])
    require(len(methods) == sum(e["type"] == "function" for e in artifact["abi"]), f"Duplicate ABI function: {name}")
    require(len(set(methods.values())) == len(methods), f"Function selector collision: {name}")
    require(methods == artifact["methodIdentifiers"], f"Production ABI/method identifier mismatch: {name}")
    require(methods == compiler_contract["evm"]["methodIdentifiers"], f"Static ABI/method identifier mismatch: {name}")
    return methods


def walk(node):
    if isinstance(node, dict):
        # Embedded Yul nodes have no Solidity declaration ID and cannot own an
        # external ABI declaration. They are outside this navigation inventory.
        if "nodeType" in node and "id" in node:
            yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


class AstIndex:
    def __init__(self, build):
        self.nodes = {}
        self.paths = {}
        self.bytes = {}
        self.contracts = {}
        self.all_nodes = []
        self.parents = {}
        for path, unit in build["output"]["sources"].items():
            source_id = unit["id"]
            self.paths[source_id] = path
            self.bytes[source_id] = build["input"]["sources"][path]["content"].encode("utf-8")
            require(unit["ast"]["absolutePath"] == path, f"AST path mismatch: {path}")
            require(unit["ast"]["src"].endswith(":" + str(source_id)), f"AST source ID mismatch: {path}")
            for node in walk(unit["ast"]):
                require(node["id"] not in self.nodes, f"Duplicate AST id {node['id']}")
                self.nodes[node["id"]] = node
                self.all_nodes.append(node)
                if node["nodeType"] == "ContractDefinition":
                    self.contracts[(path, node["name"])] = node
                    for child in node.get("nodes", []):
                        self.parents[child["id"]] = node
        for node in self.all_nodes:
            if "src" in node:
                self.location(node)

    def location(self, node):
        start, length, source_id = map(int, node["src"].split(":"))
        require(source_id in self.paths, f"Unknown AST source ID: {node['src']}")
        raw = self.bytes[source_id]
        require(start >= 0 and length >= 0 and start + length <= len(raw), f"Out-of-range AST span: {node['src']}")
        return {"path": self.paths[source_id], "line": raw[:start].count(b"\n") + 1,
                "endLine": raw[:start + length].count(b"\n") + 1, "compilerByteStart": start,
                "compilerByteLength": length, "compilerSpanSha256": sha(raw[start:start + length])}

    def text(self, node):
        start, length, source_id = map(int, node["src"].split(":"))
        return self.bytes[source_id][start:start + length].decode("utf-8")

    def typename(self, typ):
        kind = typ["nodeType"]
        if kind == "ElementaryTypeName":
            name = typ["name"]
            return {"uint": "uint256", "int": "int256", "byte": "bytes1"}.get(name, name)
        if kind == "ArrayTypeName":
            length = "" if typ.get("length") is None else typ["length"]["value"]
            return self.typename(typ["baseType"]) + "[" + length + "]"
        if kind == "UserDefinedTypeName":
            ref = self.nodes[typ["referencedDeclaration"]]
            if ref["nodeType"] == "EnumDefinition":
                return "uint8"
            if ref["nodeType"] == "ContractDefinition":
                return "address"
            if ref["nodeType"] == "StructDefinition":
                return "(" + ",".join(self.typename(x["typeName"]) for x in ref["members"]) + ")"
            if ref["nodeType"] == "UserDefinedValueTypeDefinition":
                return self.typename(ref["underlyingType"])
        raise ValueError(f"Unmapped ABI AST type: {kind}: {typ}")

    def signature(self, node):
        return node["name"] + "(" + ",".join(self.typename(x["typeName"]) for x in node["parameters"]["parameters"]) + ")"

    def declaration(self, node):
        result = {"astId": node["id"], "kind": node["nodeType"], "name": node.get("name", ""), **self.location(node)}
        parent = self.parents.get(node["id"])
        if parent:
            result["declaringContract"] = parent["name"]
        return result

    def resolve_function(self, contract, sig, sel):
        candidates = []
        for base_id in contract["linearizedBaseContracts"]:
            base = self.nodes[base_id]
            for node in base.get("nodes", []):
                if node.get("functionSelector") != sel:
                    continue
                if node["nodeType"] == "FunctionDefinition":
                    require(self.signature(node) == sig, f"AST tuple/selector mismatch: {sig}")
                    if node.get("implemented"):
                        candidates.append(node)
                elif node["nodeType"] == "VariableDeclaration":
                    candidates.append(node)
        require(candidates, f"No implementation/getter found: {contract['name']}.{sig}")
        implementation = candidates[0]
        require(implementation.get("visibility") in ["external", "public"], f"ABI function not public/external: {sig}")
        return implementation


def spec_sections():
    text = path_for(policy.SPEC).read_text(encoding="utf-8-sig")
    sections = {}
    for line, content in enumerate(text.splitlines(), 1):
        match = re.match(r"^#{2,3} (\d+(?:\.\d+)?\.?) (.+)", content)
        if match:
            sections[match[1]] = {"path": policy.SPEC, "line": line, "heading": content.lstrip("# ")}
    return text, sections


def map_specs(module, name, sections):
    if name in ["grantRole", "revokeRole", "renounceRole"]:
        keys = ["2.", "12.", "20."]
    else:
        keys = policy.FUNCTION_SECTIONS.get(name, policy.MODULES[module][1])
    require(all(key in sections for key in keys), f"Missing specification section for {module}.{name}: {keys}")
    return [sections[key] for key in keys]


def prepare_baseline():
    require(not BASELINE.exists(), "baseline.json already exists; preserve the existing freeze and review a new candidate explicitly")
    manifest = read_json(MANIFEST)
    paths = {MANIFEST, INVENTORY, BUILD_INFO, COMPILER_INPUT, HISTORY, OLD_MUTATORS, *DOCS,
             "formal/atp-v24/inventory.py", "script/DeployATP.s.sol", "foundry.toml", "remappings.txt",
             "lib/openzeppelin-contracts/package.json"}
    paths.update(p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.sol"))
    paths.update(x["artifact"]["path"] for x in manifest["modules"])
    records = [record(p) for p in sorted(paths)]
    BASELINE.write_bytes(encoded({"schema": "atp-v24-source-map-baseline-v1", "claim": "EXPLICIT_FILE_FREEZE_NOT_PROOF", "files": records}))


def load_inputs():
    baseline = json.loads(BASELINE.read_bytes())
    for item in baseline["files"]:
        require(record(item["path"]) == item, f"Frozen input missing/changed: {item['path']}")
    manifest, inventory, build = read_json(MANIFEST), read_json(INVENTORY), read_json(BUILD_INFO)
    require(build["input"] == read_json(COMPILER_INPUT), "Build-info input differs from hash-bound standard JSON input")
    sources = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.sol"))
    inventory_sources = {x["path"]: x["sha256"] for x in inventory["currentProductionSources"]}
    require(sources == sorted(inventory_sources) and len(sources) == 34, "Current source inventory differs from the 34-source candidate")
    require(set(policy.MODULES) == {x["module"] for x in manifest["modules"]} and len(manifest["modules"]) == 16, "Deployment module selection mismatch")
    frozen = {x["path"]: x["sha256"] for x in manifest["files"]}
    for item in manifest["optionalStaticEvidence"]["files"]:
        frozen[item["path"]] = item["sha256"]
    require(sha(path_for(COMPILER_INPUT).read_bytes()) == frozen[COMPILER_INPUT], "Standard JSON input hash is not manifest-bound")
    for path in sources:
        current = sha(path_for(path).read_bytes())
        require(current == inventory_sources[path] == frozen[path], f"Source/manifest/inventory mismatch: {path}")
    representations = []
    require(set(build["input"]["sources"]) == set(build["output"]["sources"]), "Compiler input/output source set mismatch")
    for path, unit in sorted(build["input"]["sources"].items()):
        raw = path_for(path).read_bytes()
        compiled = unit["content"].encode("utf-8")
        require(compiled in (raw, raw.replace(b"\r\n", b"\n")), f"Compiler input differs from raw/LF source: {path}")
        require(sha(raw) == frozen[path], f"Compiler dependency differs from frozen v2.4 manifest: {path}")
        representations.append({**record(path), "compilerContentSha256": sha(compiled), "compilerContentKeccak256": "0x" + keccak(compiled).hex(), "compilerRepresentation": "RAW" if compiled == raw else "LF_NORMALIZED"})
    return baseline, manifest, inventory, build, sources, representations


def ast_value(node, ast, seen=None):
    if not node:
        return None
    seen = set() if seen is None else seen
    kind = node["nodeType"]
    if kind == "Literal":
        if node["kind"] in ["string", "unicodeString"]:
            return {"type": "string", "value": node["value"]}
        if node["kind"] == "bool":
            return {"type": "bool", "value": node["value"] == "true"}
        if node["kind"] == "number":
            number = int(node["value"].replace("_", ""), 0) if node["value"].startswith("0x") else int(node["value"].replace("_", ""))
            units = {None: 1, "seconds": 1, "minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800, "wei": 1, "gwei": 10 ** 9, "ether": 10 ** 18}
            require(node.get("subdenomination") in units, "Unmapped constant unit")
            return {"type": "uint", "value": str(number * units[node.get("subdenomination")])}
    if kind in ["Identifier", "MemberAccess"]:
        if node.get("memberName") == "selector":
            ref = node["expression"].get("referencedDeclaration")
            if ref in ast.nodes and ast.nodes[ref]["nodeType"] == "FunctionDefinition":
                function_signature = ast.signature(ast.nodes[ref])
                return {"type": "bytes4", "value": "0x" + selector(function_signature), "canonicalSignature": function_signature}
        ref = node.get("referencedDeclaration")
        if ref in ast.nodes and ref not in seen:
            seen = seen | {ref}
            return ast_value(ast.nodes[ref].get("value"), ast, seen)
    if kind == "FunctionCall" and node.get("kind") == "typeConversion" and len(node["arguments"]) == 1:
        if node["expression"].get("typeName", {}).get("name") == "bytes":
            value = ast_value(node["arguments"][0], ast, seen)
            if value and value["type"] == "string":
                return value
    if kind == "FunctionCall" and node["expression"].get("name") == "keccak256" and len(node["arguments"]) == 1:
        value = ast_value(node["arguments"][0], ast, seen)
        if value and value["type"] == "string":
            return {"type": "bytes32", "value": "0x" + keccak(value["value"].encode()).hex(), "preimageUtf8": value["value"]}
    if kind == "BinaryOperation":
        lhs, rhs = ast_value(node["leftExpression"], ast, seen), ast_value(node["rightExpression"], ast, seen)
        if lhs and rhs and lhs["type"] == rhs["type"] == "uint":
            left, right = int(lhs["value"]), int(rhs["value"])
            ops = {"<<": lambda: left << right, ">>": lambda: left >> right, "|": lambda: left | right,
                   "&": lambda: left & right, "+": lambda: left + right, "-": lambda: left - right,
                   "*": lambda: left * right, "/": lambda: left // right, "%": lambda: left % right}
            if node["operator"] in ops:
                return {"type": "uint", "value": str(ops[node["operator"]]())}
    return None


def build_map():
    baseline, manifest, inventory, build, source_paths, representations = load_inputs()
    ast = AstIndex(build)
    spec_text, sections = spec_sections()
    spec_enums = {name: [x.strip() for x in re.sub(r"//[^\n]*", "", body).split(",") if x.strip()] for name, body in re.findall(r"enum (\w+)\s*\{([^}]+)\}", spec_text)}
    norms_seen = set()
    event_defs, error_defs, emit_sites = defaultdict(list), defaultdict(list), defaultdict(list)
    for node in ast.all_nodes:
        if node["nodeType"] in ["EventDefinition", "ErrorDefinition"]:
            sig = ast.signature(node)
            if node["nodeType"] == "EventDefinition":
                require(node["eventSelector"] == keccak(sig.encode()).hex(), f"AST event signature mismatch: {sig}")
                event_defs[sig].append(node)
            else:
                require(node["errorSelector"] == selector(sig), f"AST error signature mismatch: {sig}")
                error_defs[sig].append(node)
        if node["nodeType"] == "EmitStatement":
            ref = node["eventCall"]["expression"]["referencedDeclaration"]
            emit_sites[ref].append(ast.location(node))
    modules, entrypoints = [], []
    for module_record in manifest["modules"]:
        name = module_record["module"]
        source, _, packages, expected_mutators = policy.MODULES[name]
        artifact_record = module_record["artifact"]
        require(sha(path_for(artifact_record["path"]).read_bytes()) == artifact_record["sha256"], f"Production artifact hash mismatch: {name}")
        artifact = read_json(artifact_record["path"])
        contract_output = build["output"]["contracts"][source][name]
        methods = check_artifact(artifact, contract_output, name)
        require(artifact["metadata"]["settings"]["compilationTarget"] == {source: name}, f"Swapped module target: {name}")
        require(normalized_abi(artifact["metadata"]["output"]["abi"]) == normalized_abi(artifact["abi"]), f"Metadata/artifact ABI mismatch: {name}")
        for path, item in artifact["metadata"]["sources"].items():
            raw = path_for(path).read_bytes()
            require(item["keccak256"] in ["0x" + keccak(raw).hex(), "0x" + keccak(raw.replace(b"\r\n", b"\n")).hex()], f"Compiler metadata source mismatch: {name}:{path}")
        contract = ast.contracts[(source, name)]
        abi_records = []
        actual_mutators = []
        for entry in artifact["abi"]:
            kind = entry["type"]
            sig = signature(entry)
            abi_record = {"kind": kind, "signature": sig, "abi": entry}
            if kind == "function":
                sel = methods[sig]
                node = ast.resolve_function(contract, sig, sel)
                is_mutator = entry["stateMutability"] not in ["view", "pure"]
                if is_mutator:
                    actual_mutators.append(entry["name"])
                require(node.get("stateMutability", "view") == entry["stateMutability"], f"AST/ABI mutability mismatch: {name}.{sig}")
                if node["nodeType"] == "FunctionDefinition":
                    require([ast.typename(p["typeName"]) for p in node["returnParameters"]["parameters"]] == [canonical_type(p) for p in entry.get("outputs", [])], f"AST/ABI return tuple mismatch: {name}.{sig}")
                refs = {}
                for child in walk(node.get("body", {})):
                    ref = child.get("referencedDeclaration")
                    if ref in ast.nodes and ast.nodes[ref]["nodeType"] in ["FunctionDefinition", "ModifierDefinition"]:
                        refs[ref] = ast.declaration(ast.nodes[ref])
                modifiers = []
                for mod in node.get("modifiers", []):
                    ref = mod["modifierName"].get("referencedDeclaration")
                    if ref in ast.nodes:
                        modifiers.append(ast.declaration(ast.nodes[ref]))
                decl = ast.declaration(node)
                item = {"module": name, "signature": sig, "selector": "0x" + sel, "stateMutability": entry["stateMutability"],
                        "classification": "MUTATOR" if is_mutator else "SECURITY_RELEVANT_READ_CONSERVATIVE_SUPERSET",
                        "implementation": decl, "inheritedImplementation": decl.get("declaringContract") != name,
                        "generatedGetter": node["nodeType"] == "VariableDeclaration", "abi": entry,
                        "modifiers": modifiers, "syntacticFunctionReferences": sorted(refs.values(), key=lambda x: (x["path"], x["line"])),
                        "specification": map_specs(name, entry["name"], sections), "formalWorkPackages": packages,
                        "formalCoverage": dict(policy.FORMAL_STATUS), "mappingStatus": "DECLARATION_AND_ABI_LINKED_SEMANTICS_UNPROVED"}
                entrypoints.append(item)
                abi_record.update({"selector": "0x" + sel, "implementation": decl})
            elif kind in ["event", "error"]:
                defs = event_defs[sig] if kind == "event" else error_defs[sig]
                require(defs, f"No AST definition for {kind}: {name}:{sig}")
                # Keep compiler-used IDs separate from same-signature declarations in other modules.
                used = set(contract["usedEvents"] if kind == "event" else contract["usedErrors"])
                abi_record["declarations"] = [{**ast.declaration(n), "compilerUsedByModule": n["id"] in used} for n in defs]
                if kind == "event":
                    abi_record["topic0"] = None if entry["anonymous"] else "0x" + keccak(sig.encode()).hex()
                    abi_record["eventSignatureHash"] = "0x" + keccak(sig.encode()).hex()
                    abi_record["emitSitesForCompilerUsedDeclarations"] = [site for n in defs if n["id"] in used for site in emit_sites[n["id"]]]
                    abi_record["emitSiteScope"] = "Syntactic emit sites for used declaration IDs; not a proved runtime reachability/callgraph result."
                else:
                    abi_record["selector"] = "0x" + selector(sig)
            elif kind == "constructor":
                nodes = [n for n in contract["nodes"] if n["nodeType"] == "FunctionDefinition" and n.get("kind") == "constructor"]
                require(len(nodes) == 1, f"Constructor AST missing: {name}")
                require([ast.typename(p["typeName"]) for p in nodes[0]["parameters"]["parameters"]] == [canonical_type(p) for p in entry["inputs"]], f"Constructor ABI mismatch: {name}")
                abi_record["implementation"] = ast.declaration(nodes[0])
                abi_record["formalCoverage"] = dict(policy.FORMAL_STATUS)
            else:
                raise ValueError(f"Unmapped ABI kind {name}: {kind}")
            abi_records.append(abi_record)
        require(Counter(actual_mutators) == Counter(expected_mutators.split()), f"Unmapped/missing mutator in policy: {name}: {actual_mutators}")
        modules.append({"module": name, "source": source, "artifact": record(artifact_record["path"]),
                        "compilerVersion": artifact["metadata"]["compiler"]["version"], "settings": artifact["metadata"]["settings"],
                        "abiSha256": obj_hash(artifact["abi"]), "methodIdentifiers": methods, "abi": abi_records,
                        "linearizedBases": [ast.declaration(ast.nodes[i]) for i in contract["linearizedBaseContracts"]],
                        "constructorsAndCreation": "Constructor declaration mapped; constructor execution/deployed wiring not proved by this map."})
    enums, constants, source_records = [], [], []
    for path in source_paths:
        production_nodes = [n for n in ast.all_nodes if ast.paths[int(n["src"].split(":")[2])] == path]
        declared_contracts = [n for n in production_nodes if n["nodeType"] == "ContractDefinition"]
        selected = [name for name, value in policy.MODULES.items() if value[0] == path]
        classification = "SELECTED_DEPLOYMENT_MODULE" if selected else "LEGACY_EXCLUDED" if path in ["src/resolution/ResolutionManager.sol", "src/interfaces/IResolutionManager.sol"] else "INTERFACE" if "/interfaces/" in path else "LIBRARY_OR_SHARED_TYPES"
        source_records.append({**record(path), "classification": classification, "selectedModules": selected,
                               "declaredTypes": [{"name": n["name"], "kind": n["contractKind"], **ast.location(n)} for n in declared_contracts]})
        for node in production_nodes:
            if node["nodeType"] == "EnumDefinition":
                members = [x["name"] for x in node["members"]]
                live_normative = node["name"] in spec_enums and classification != "LEGACY_EXCLUDED"
                if live_normative:
                    require(members == spec_enums[node["name"]], f"Normative enum order mismatch: {path}:{node['name']}")
                    norms_seen.add(node["name"])
                enums.append({**ast.declaration(node), "members": [{"name": n, "ordinal": i} for i, n in enumerate(members)],
                              "specificationStatus": "EXACT_NORMATIVE_ENUM_MATCH" if live_normative else "LEGACY_EXCLUDED" if classification == "LEGACY_EXCLUDED" else "SOURCE_ONLY_NO_ENUM_BLOCK_IN_SPEC"})
            if node["nodeType"] == "VariableDeclaration" and node.get("constant"):
                evaluated = ast_value(node.get("value"), ast)
                typehash = "TYPEHASH" in node["name"]
                require(not typehash or evaluated and evaluated["type"] == "bytes32", f"Unresolved typehash: {path}:{node['name']}")
                preimage = evaluated.get("preimageUtf8") if evaluated else None
                require(not typehash or preimage in spec_text, f"Typehash preimage absent from normative spec: {path}:{node['name']}")
                constants.append({**ast.declaration(node), "isTypehash": typehash, "visibility": node["visibility"],
                                  "declaredType": node["typeDescriptions"]["typeString"],
                                  "expression": ast.text(node["value"]) if node.get("value") else None, "evaluated": evaluated,
                                  "preimageOccursVerbatimInNormativeSpec": preimage in spec_text if preimage else None,
                                  "formalStatus": "LITERAL_OR_CONSTANT_EXPRESSION_EVALUATION_ONLY_NOT_HASH_USE_PROOF"})
    require(norms_seen == set(spec_enums), f"Normative enum missing from source map: {set(spec_enums) - norms_seen}")
    require(all(c["evaluated"] is not None for c in constants), "A source constant requires an explicit evaluator/mapping review")
    historical = []
    history_text = path_for(HISTORY).read_text(encoding="utf-8-sig")
    for line, row in enumerate(history_text.splitlines(), 1):
        match = re.match(r"\s*- \{id: ([^,]+), clause: ([^,]+),", row)
        if not match:
            continue
        claim_id, clause = match.groups()
        old_source = "src/resolution/ResolutionManager.sol" in row
        if claim_id in policy.REPLACED_HISTORICAL_CLAIMS:
            disposition, reason = "REPLACED_STATEMENT_REQUIRED", policy.REPLACED_HISTORICAL_CLAIMS[claim_id]
        elif old_source:
            disposition, reason = "REPLACED_SOURCE_COMPOSITION_REQUIRED", "Historical ResolutionManager footprint must be replaced with current ACM/award and actual callers; prior result does not transfer."
        else:
            disposition, reason = "RETAIN_CLAIM_INTENT_REPROVE_CURRENT_SCOPE", "Candidate invariant intent retained for review; current premises, semantics and source/bytecode refinement remain unproved."
        historical.append({"id": claim_id, "clause": clause, "sourceCatalog": HISTORY, "line": line, "originalRowSha256": sha(row.encode()),
                           "disposition": disposition, "reason": reason, "v24ProofStatus": "OPEN_NO_HISTORICAL_RESULT_TRANSFER"})
    require(len(historical) == 83 and len({r["id"] for r in historical}) == 83, "Historical claim inventory changed or duplicated")
    old_entries = list(csv.DictReader(io.StringIO(path_for(OLD_MUTATORS).read_text(encoding="utf-8-sig"))))
    old_dispositions = []
    for old in old_entries:
        old_name = old["signature"].split("(", 1)[0]
        candidates = [e["signature"] for e in entrypoints if e["classification"] == "MUTATOR" and e["module"] == old["contract"] and e["signature"].split("(", 1)[0] == old_name]
        disposition = "NOT_APPLICABLE_SELECTED_V24_STACK" if old["contract"] not in policy.MODULES else "ABSENT_REPLACEMENT_REVIEW_REQUIRED" if not candidates else "REMAP_CURRENT_ABI_AND_SEMANTICS"
        if old["contract"] == "AtomCore" and old_name == "resolveDispute":
            candidates = [e["signature"] for e in entrypoints if e["module"] == "AtomCore" and e["signature"].split("(", 1)[0] in ["finalizeDisputeByConsensus", "finalizeDisputeByAward"]]
            disposition = "REPLACED_ENTRYPOINT_FAMILY_NO_PROOF_TRANSFER"
        old_dispositions.append({"historicalContract": old["contract"], "historicalSignature": old["signature"], "historicalSource": old["source"],
                                 "currentNameCandidates": candidates, "disposition": disposition,
                                 "v24ProofStatus": "OPEN_NO_HISTORICAL_RESULT_TRANSFER",
                                 "comparisonLimit": "Historical tuple placeholders lack component schemas; name overlap is not ABI or semantic equivalence."})
    require(len(old_dispositions) == 77, "Historical entrypoint inventory changed")
    count = Counter(e["classification"] for e in entrypoints)
    result = {"schema": "atp-v24-source-abi-map-v1", "claim": "F24_0_STRUCTURAL_CONFORMANCE_ONLY_NOT_FORMAL_PROOF",
              "generator": record((HERE / "build_source_map.py").relative_to(ROOT).as_posix()),
              "mappingPolicy": record((HERE / "mapping_policy.py").relative_to(ROOT).as_posix()),
              "baseline": record(BASELINE.relative_to(ROOT).as_posix()), "boundInputs": baseline["files"],
              "compilerSourceRepresentations": representations, "sources": source_records, "modules": modules,
              "entrypoints": sorted(entrypoints, key=lambda e: (e["module"], e["signature"])), "enums": enums, "constants": constants,
              "historicalClaimDispositions": historical,
              "historicalEntrypointDispositions": old_dispositions,
              "counts": {"productionSources": len(source_records), "compilerSourceUnits": len(representations), "deploymentModules": len(modules),
                         "mutators": count["MUTATOR"], "securityRelevantReadSuperset": count["SECURITY_RELEVANT_READ_CONSERVATIVE_SUPERSET"],
                         "eventAbiEntries": sum(x["kind"] == "event" for m in modules for x in m["abi"]),
                         "errorAbiEntries": sum(x["kind"] == "error" for m in modules for x in m["abi"]),
                         "constructorAbiEntries": sum(x["kind"] == "constructor" for m in modules for x in m["abi"]),
                         "sourceEnums": len(enums), "normativeEnumsMatched": len(norms_seen), "sourceConstants": len(constants),
                         "sourceTypehashConstants": sum(c["isTypehash"] for c in constants), "historicalClaims": len(historical), "historicalEntrypoints": len(old_dispositions)},
              "limits": ["AST and ABI are pre-existing compiler outputs, checked against source/input hashes and each other; compiler is not replayed here.",
                         "Source locations and syntactic references establish navigation, not complete transitive reachability, authority enforcement or formal refinement.",
                         "All public views/pure functions are included conservatively; no security-relevant ABI read is silently excluded.",
                         "Every entrypoint remains explicitly unproved by this map, including inherited OpenZeppelin methods and generated getters.",
                         "A matching signature/typehash/enum is not a proof that its semantics or all hash inputs are correctly enforced.",
                         "Event locations are syntactic candidate sites, not a claim that every ABI event can be emitted by every selected module.",
                         "All 83 historical claims receive a current disposition; no historical proof status is transferred.",
                         "Legacy ResolutionManager and IResolutionManager remain source-inventoried but excluded from the 16 selected modules.",
                         "No build, Solidity test, symbolic proof, model check, deployed runtime readback or network operation is performed."]}
    require(result["counts"]["mutators"] == 79, "Unexpected candidate mutator total")
    return result


def render_csv(result):
    buffer = io.StringIO(newline="")
    fields = ["module", "classification", "signature", "selector", "state_mutability", "source", "source_line", "declaring_contract", "inherited", "spec_sections", "formal_work_packages", "formal_status"]
    writer = csv.DictWriter(buffer, fields, lineterminator="\n")
    writer.writeheader()
    for row in result["entrypoints"]:
        d = row["implementation"]
        writer.writerow({"module": row["module"], "classification": row["classification"], "signature": row["signature"], "selector": row["selector"],
                         "state_mutability": row["stateMutability"], "source": d["path"], "source_line": d["line"], "declaring_contract": d.get("declaringContract", ""),
                         "inherited": row["inheritedImplementation"], "spec_sections": "; ".join(s["heading"] for s in row["specification"]),
                         "formal_work_packages": "; ".join(row["formalWorkPackages"]), "formal_status": row["formalCoverage"]["implementationRefinement"]})
    return buffer.getvalue().encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--initialize-baseline", action="store_true")
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.initialize_baseline:
        prepare_baseline()
        print("Created explicit source-map baseline; not a formal proof.")
        return
    result = build_map()
    outputs = {"source-abi-map.json": encoded(result), "entrypoints.csv": render_csv(result)}
    if args.write:
        for name, data in outputs.items():
            (HERE / name).write_bytes(data)
    else:
        for name, data in outputs.items():
            require((HERE / name).read_bytes() == data, f"Missing/stale generated map: {name}; --check never rewrites evidence")
    print(json.dumps({"status": "STRUCTURAL_MAP_CHECKED_NOT_PROOF", "counts": result["counts"],
                      "outputs": [{"path": (HERE / n).relative_to(ROOT).as_posix(), "sha256": sha(b), "bytes": len(b)} for n, b in outputs.items()]}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, FileNotFoundError) as error:
        print(f"SOURCE_MAP_CHECK_FAILED: {error}", file=sys.stderr)
        raise SystemExit(1)
