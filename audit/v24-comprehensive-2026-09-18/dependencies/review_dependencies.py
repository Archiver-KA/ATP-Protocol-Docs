"""Reproducible source/settings checks for compiler and dependency advisory applicability."""
from pathlib import Path
import hashlib
import io
import json
import re
import urllib.request
import zipfile
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OZ_ARCHIVE_SHA256 = "ca49e0776066328da0087977864dfaef0d5e54a0ea9859236a7cd9ad02abb9e5"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def components(graph):
    index = 0
    indices, low, stack, active, answer = {}, {}, [], set(), []

    def visit(node):
        nonlocal index
        indices[node] = low[node] = index
        index += 1
        stack.append(node)
        active.add(node)
        for nxt in graph[node]:
            if nxt not in indices:
                visit(nxt)
                low[node] = min(low[node], low[nxt])
            elif nxt in active:
                low[node] = min(low[node], indices[nxt])
        if low[node] == indices[node]:
            group = []
            while True:
                item = stack.pop()
                active.remove(item)
                group.append(item)
                if item == node:
                    break
            if len(group) > 1 or node in graph[node]:
                answer.append(group)

    for node in graph:
        if node not in indices:
            visit(node)
    return answer


def main():
    retrieval_path = HERE / "retrieval.json"
    retrieval = json.loads(retrieval_path.read_text(encoding="utf-8"))
    for record in retrieval:
        assert sha((HERE / record["file"]).read_bytes()) == record["sha256"], "Public acquisition hash mismatch"
    build_path = ROOT / ".audit-tools/v24-static-out/build-info/c82cd3bd85bcfd59.json"
    bound_path = ROOT / "audit/results/v2.4-ra-2026-09-18-solc-input-c82cd3bd85bcfd59.json"
    build = json.loads(build_path.read_text(encoding="utf-8"))
    bound = json.loads(bound_path.read_text(encoding="utf-8"))
    assert build["input"] == bound, "AST build input differs from bound compiler input"
    source_records = []
    for name, source in bound["sources"].items():
        disk = (ROOT / name).read_bytes()
        content = source["content"].encode()
        assert content in (disk, disk.replace(b"\r\n", b"\n")), name
        source_records.append({"path": name, "sha256": sha(disk)})

    nodes = {}
    function_source = {}
    assembly = []
    storage_operations = []
    state_types = []
    structs = {}
    for source, value in build["output"]["sources"].items():
        for node in walk(value["ast"]):
            if node.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") and node.get("body"):
                nodes[node["id"]] = node
                function_source[node["id"]] = source
            if node.get("nodeType") == "StructDefinition":
                structs[node["id"]] = node
            if node.get("nodeType") == "InlineAssembly":
                assembly.append((source, node))
            if node.get("nodeType") == "VariableDeclaration" and node.get("stateVariable"):
                state_types.append({"source": source, "name": node.get("name"),
                                    "type": node.get("typeDescriptions", {}).get("typeString")})
            if node.get("nodeType") == "YulAssignment" and any(
                x.get("name", "").endswith(".slot") for x in node.get("variableNames", [])
            ):
                storage_operations.append({"source": source, "src": node.get("src"), "node": node})

    graph = {i: set() for i in nodes}
    overriders = {i: set() for i in nodes}
    for id_, fn in nodes.items():
        for base in fn.get("baseFunctions", []) + fn.get("baseModifiers", []):
            if base in overriders:
                overriders[base].add(id_)
    for _ in range(len(nodes)):
        changed = False
        for id_, children in overriders.items():
            expanded = set(children)
            for child in children:
                expanded.update(overriders[child])
            if expanded != children:
                overriders[id_] = expanded
                changed = True
        if not changed:
            break
    unresolved = []
    external_count = 0
    for id_, fn in nodes.items():
        for modifier in fn.get("modifiers", []):
            ref = modifier.get("modifierName", {}).get("referencedDeclaration")
            if ref in graph:
                graph[id_].add(ref)
                graph[id_].update(overriders[ref])
        # Include modifier/base-constructor argument expressions as well as the body.
        for call in walk(fn):
            if call.get("nodeType") != "FunctionCall":
                continue
            expr = call.get("expression", {})
            typ = expr.get("typeDescriptions", {}).get("typeIdentifier", "")
            if typ.startswith("t_function_external"):
                external_count += 1
                continue
            ref = expr.get("referencedDeclaration")
            if ref in graph:
                graph[id_].add(ref)
                is_super = expr.get("expression", {}).get("name") == "super"
                if not is_super:
                    graph[id_].update(overriders[ref])
            elif typ.startswith("t_function_internal"):
                unresolved.append({"source": function_source[id_], "function": fn.get("name"),
                                   "expression": expr, "callSrc": call.get("src")})

    cycles = [[{"source": function_source[i], "name": nodes[i]["name"], "id": i}
               for i in group] for group in components(graph)]
    struct_graph = {i: set() for i in structs}
    for id_, definition in structs.items():
        for node in walk(definition.get("members", [])):
            ref = node.get("referencedDeclaration")
            if ref in structs:
                struct_graph[id_].add(ref)
    recursive_structs = [[structs[i]["canonicalName"] for i in group]
                         for group in components(struct_graph)]
    yul_cycles = []
    for source, block in assembly:
        defs = {n["name"]: n for n in walk(block.get("AST", {}))
                if n.get("nodeType") == "YulFunctionDefinition"}
        yul_graph = {k: set() for k in defs}
        for name, fn in defs.items():
            for call in walk(fn["body"]):
                if call.get("nodeType") == "YulFunctionCall":
                    callee = call.get("functionName", {}).get("name")
                    if callee in defs:
                        yul_graph[name].add(callee)
        for group in components(yul_graph):
            yul_cycles.append({"source": source, "assemblySrc": block["src"], "cycle": group})

    # Compare actually compiled OZ source closure to an official pinned release archive.
    archive = HERE / "openzeppelin-contracts-v5.0.2.zip"
    url = "https://codeload.github.com/OpenZeppelin/openzeppelin-contracts/zip/refs/tags/v5.0.2"
    if not archive.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "ATP-local-verification"})
        downloaded = urllib.request.urlopen(req, timeout=60).read()
        assert sha(downloaded) == OZ_ARCHIVE_SHA256, "Upstream archive differs from reviewed pin"
        archive.write_bytes(downloaded)
    assert sha(archive.read_bytes()) == OZ_ARCHIVE_SHA256, "Cached archive differs from reviewed pin"
    assert any(x["file"] == archive.name and x["url"] == url and x["sha256"] == OZ_ARCHIVE_SHA256
               for x in retrieval), "Archive has no matching recorded acquisition"
    upstream = zipfile.ZipFile(io.BytesIO(archive.read_bytes()))
    comparisons = []
    prefix = "lib/openzeppelin-contracts/"
    for source in bound["sources"]:
        if source.startswith(prefix):
            relative = source[len(prefix):]
            official = upstream.read("openzeppelin-contracts-5.0.2/" + relative)
            actual = (ROOT / source).read_bytes()
            comparisons.append({"path": source, "localSha256": sha(actual), "upstreamSha256": sha(official),
                                "equalAfterLFNormalization": actual.replace(b"\r\n", b"\n") == official.replace(b"\r\n", b"\n")})

    report = {
        "createdAtUtc": datetime.now(timezone.utc).isoformat(),
        "scope": "Source/settings applicability evidence; not absence-of-bugs or compiler-correctness proof",
        "runnerSha256": sha(Path(__file__).read_bytes()),
        "retrievalManifestSha256": sha(retrieval_path.read_bytes()),
        "publicInputHashes": {x["file"]: x["sha256"] for x in retrieval},
        "compiler": build.get("solcLongVersion", build.get("solcVersion")),
        "settings": {k: bound["settings"].get(k) for k in ["optimizer", "viaIR", "evmVersion"]},
        "boundCompilerInputSha256": sha(bound_path.read_bytes()),
        "astBuildInfoSha256": sha(build_path.read_bytes()),
        "sources": source_records,
        "functionCountWithBodies": len(nodes),
        "resolvedCallEdges": sum(map(len, graph.values())),
        "externalCallEdgesExcluded": external_count,
        "internalCallCycles": cycles,
        "graphIncludesModifiersAndPossibleOverrides": True,
        "recursiveStructTypes": recursive_structs,
        "unresolvedInternalCalls": unresolved,
        "inlineAssemblyBlocks": len(assembly),
        "inlineAssemblyFunctionCycles": yul_cycles,
        "storageSlotAssignments": storage_operations,
        "stateVariableTypes": state_types,
        "openzeppelin": {"version": "5.0.2", "archiveUrl": url, "archiveSha256": sha(archive.read_bytes()),
                          "compiledSourceComparisons": comparisons,
                          "allCompiledSourcesMatch": all(x["equalAfterLFNormalization"] for x in comparisons)},
        "limitations": [
            "AST came from retained compiler build-info; matching input is checked but compiler output is not independently reproduced here.",
            "Internal graph records resolved declaration edges; unresolved function pointers or virtual dispatch require manual review.",
            "External contract calls use distinct EVM memory frames; they are not the internal recursion trigger in the spill advisories.",
            "Inline Yul graph does not include compiler-generated Yul helpers; recursive type/helper conditions require separate review.",
            "Storage boundary review relies on recorded slot assignments/types and ordinary hashed storage collision assumptions.",
        ],
    }
    (HERE / "applicability-evidence.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ["compiler", "functionCountWithBodies", "resolvedCallEdges", "externalCallEdgesExcluded", "internalCallCycles", "inlineAssemblyFunctionCycles"]}, indent=2))
    print("unresolved calls", len(unresolved), "slot assignments", len(storage_operations))
    for x in unresolved:
        print("UNRESOLVED", x["source"], x["function"], x["expression"].get("name", x["expression"].get("memberName")))
    print("OZ compiled files", len(comparisons), "all match", report["openzeppelin"]["allCompiledSourcesMatch"])


if __name__ == "__main__":
    main()
