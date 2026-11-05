"""Independent read-only replay of scoped review inputs; writes only this directory."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import io
import json
import zipfile

import z3

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ECON = ROOT / "formal/atp-v24/economics"
DEPS = ROOT / "audit/v24-comprehensive-2026-09-18/dependencies"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def walk(item):
    if isinstance(item, dict):
        yield item
        for value in item.values():
            yield from walk(value)
    elif isinstance(item, list):
        for value in item:
            yield from walk(value)


def main():
    inputs = [ECON / "prove_economics.py", ECON / "README.md", ECON / "evidence-full-rates/result.json",
              DEPS / "review_dependencies.py", DEPS / "REVIEW.md", DEPS / "applicability-evidence.json",
              DEPS / "retrieval.json", DEPS / "solidity-bugs.json", DEPS / "openzeppelin-advisories.json",
              DEPS / "openzeppelin-contracts-v5.0.2.zip"]
    report = {"startedAtUtc": datetime.now(timezone.utc).isoformat(),
              "scope": "Independent local query replay, satisfiable-premise checks, omitted syntactic-call inventory and cached archive comparison. No Solidity/EVM proof or broad certification.",
              "inputHashes": {p.relative_to(ROOT).as_posix(): digest(p) for p in inputs},
              "runnerSha256": digest(Path(__file__)), "solverVersion": z3.get_version_string()}
    canonical = json.loads((ECON / "evidence-full-rates/result.json").read_bytes())
    report["economicRunnerBindingMatches"] = canonical["runnerSha256"] == digest(ECON / "prove_economics.py")
    report["economicSourceBindings"] = {path: digest(ROOT / path) == h for path, h in canonical["sourceHashes"].items()}
    rows = []
    for query in canonical["results"]:
        path = ECON / "evidence-full-rates" / (query["id"] + ".smt2")
        assertions = z3.parse_smt2_file(str(path))
        solver = z3.Solver()
        solver.set(timeout=query["timeoutMs"], random_seed=0)
        solver.add(assertions)
        actual = str(solver.check())
        # The runner writes assumptions first and one violation/witness assertion last.
        # This independently detects contradictory premises for every stored obligation.
        premise_solver = z3.Solver()
        premise_solver.set(timeout=query["timeoutMs"], random_seed=0)
        premise_solver.add(*list(assertions)[:-1])
        premise_actual = str(premise_solver.check())
        row = {"id": query["id"], "querySha256": digest(path), "hashMatchesRecorded": digest(path) == query["querySha256"],
               "expected": query["expected"], "replayed": actual, "recorded": query["result"],
               "premisesWithoutFinalAssertion": premise_actual, "assertionCount": len(assertions)}
        rows.append(row)
    report["queryReplays"] = rows
    report["allQueriesAndPremisesMatch"] = all(r["hashMatchesRecorded"] and r["replayed"] == r["recorded"] == r["expected"] and r["premisesWithoutFinalAssertion"] == "sat" for r in rows)
    build = json.loads((ROOT / ".audit-tools/v24-static-out/build-info/c82cd3bd85bcfd59.json").read_bytes())
    omitted_calls, yul_functions, raw_storage_ops, function_pointer_declarations = [], [], [], []
    for source, unit in build["output"]["sources"].items():
        for node in walk(unit["ast"]):
            if node.get("nodeType") in ["FunctionDefinition", "ModifierDefinition"]:
                for child in walk(node.get("modifiers", [])):
                    if child.get("nodeType") == "FunctionCall":
                        expr = child.get("expression", {})
                        omitted_calls.append({"source": source, "function": node.get("name"), "src": child.get("src"),
                                              "referencedDeclaration": expr.get("referencedDeclaration"),
                                              "typeIdentifier": expr.get("typeDescriptions", {}).get("typeIdentifier"),
                                              "name": expr.get("name", expr.get("memberName"))})
            if node.get("nodeType") == "YulFunctionDefinition":
                yul_functions.append({"source": source, "name": node.get("name"), "src": node.get("src")})
            if node.get("nodeType") == "YulFunctionCall" and node.get("functionName", {}).get("name") in ["sload", "sstore", "tload", "tstore"]:
                raw_storage_ops.append({"source": source, "src": node.get("src"), "node": node})
            if node.get("nodeType") == "VariableDeclaration" and node.get("typeDescriptions", {}).get("typeIdentifier", "").startswith("t_function_internal"):
                function_pointer_declarations.append({"source": source, "name": node.get("name"), "src": node.get("src")})
    report["callsInsideModifierOrConstructorArgumentsNotWalkedByReviewedGraph"] = omitted_calls
    report["sourceYulFunctionDefinitions"] = yul_functions
    report["rawStorageOpcodeSites"] = raw_storage_ops
    report["internalFunctionPointerDeclarations"] = function_pointer_declarations
    archive = DEPS / "openzeppelin-contracts-v5.0.2.zip"
    comparisons = []
    with zipfile.ZipFile(io.BytesIO(archive.read_bytes())) as zip_data:
        for source in build["input"]["sources"]:
            prefix = "lib/openzeppelin-contracts/"
            if source.startswith(prefix):
                current = (ROOT / source).read_bytes()
                upstream = zip_data.read("openzeppelin-contracts-5.0.2/" + source[len(prefix):])
                comparisons.append({"source": source, "normalizedBytesEqual": current.replace(b"\r\n", b"\n") == upstream.replace(b"\r\n", b"\n")})
    report["openzeppelinCachedArchiveComparisons"] = comparisons
    report["openzeppelinCacheAcquisitionRecordedInRetrieval"] = any(x.get("file") == archive.name for x in json.loads((DEPS / "retrieval.json").read_bytes()))
    report["finishedAtUtc"] = datetime.now(timezone.utc).isoformat()
    report["inputsChangedDuringReview"] = [p.relative_to(ROOT).as_posix() for p in inputs if report["inputHashes"][p.relative_to(ROOT).as_posix()] != digest(p)]
    (HERE / "replay.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"queries": len(rows), "allQueriesAndPremisesMatch": report["allQueriesAndPremisesMatch"],
                      "modifierArgumentCalls": omitted_calls, "yulFunctions": len(yul_functions),
                      "rawStorageOpcodeSites": len(raw_storage_ops), "internalFunctionPointers": len(function_pointer_declarations),
                      "OZFiles": len(comparisons), "OZAllMatch": all(x["normalizedBytesEqual"] for x in comparisons),
                      "OZAcquisitionInRetrieval": report["openzeppelinCacheAcquisitionRecordedInRetrieval"],
                      "inputsChangedDuringReview": report["inputsChangedDuringReview"]}, indent=2))


if __name__ == "__main__":
    main()
