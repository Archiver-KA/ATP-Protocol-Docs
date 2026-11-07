"""Explain preserved strict mismatches; never changes comparison/canonical evidence."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from comparison import json_bytes, sha

HERE = Path(__file__).resolve().parent


def record(path):
    return {"path": path.relative_to(HERE).as_posix(), "sha256": sha(path.read_bytes())}


def abi_diagnostic(actual, expected):
    # Entry byte strings are exact JSON-tree representations, including every
    # optional field. This only diagnoses array permutation; it cannot repair
    # an entry, add omitted outputs or reconcile anything in the strict result.
    left = [json_bytes(x) for x in actual]
    right = [json_bytes(x) for x in expected]
    indexes = defaultdict(list)
    for i, entry in enumerate(right):
        indexes[entry].append(i)
    seen = Counter()
    mapping = []
    for i, entry in enumerate(left):
        occurrence = seen[entry]
        seen[entry] += 1
        choices = indexes[entry]
        mapping.append({"nativeCompilerIndex": i, "retainedIndex": choices[occurrence] if occurrence < len(choices) else None,
                        "exactEntryJsonSha256": sha(entry), "type": actual[i].get("type"), "name": actual[i].get("name")})
    return {"exactArrayEquality": actual == expected,
            "sameExactEntriesWithMultiplicityIgnoringArrayOrder": Counter(left) == Counter(right),
            "nativeEntryCount": len(left), "retainedEntryCount": len(right),
            "entryIndexMapping": mapping,
            "nativeUnmatchedEntries": [json.loads(x) for x in (Counter(left) - Counter(right)).elements()],
            "retainedUnmatchedEntries": [json.loads(x) for x in (Counter(right) - Counter(left)).elements()],
            "limitation": "Diagnostic permutation check only; original strict ABI array mismatch remains FAIL."}


def main():
    folder = (HERE / sys.argv[1]).resolve()
    if not folder.is_relative_to(HERE / "runs"):
        raise ValueError("Expected preserved run directory")
    inputs = [folder / n for n in ["result.json", "comparison.json", "compiler-output.json.raw", "reference-snapshot.json"]]
    before = [record(p) for p in inputs]
    result, comparison, output, references = [json.loads(p.read_bytes()) for p in inputs]
    rows = []
    for reference in references:
        name, source = reference["module"], reference["source"]
        actual = output["contracts"][source][name]
        static = reference["retainedStaticContract"]
        production = reference["mappedProductionArtifact"]
        row = {"module": name, "againstRetainedStaticAbi": abi_diagnostic(actual["abi"], static["abi"]),
               "againstMappedProductionAbi": abi_diagnostic(actual["abi"], production["abi"])}
        row["immutableReferences"] = {}
        for label, value in [("nativeCompiler", actual["evm"]["deployedBytecode"]),
                             ("retainedStatic", static["evm"]["deployedBytecode"]),
                             ("mappedProduction", production["deployedBytecode"])]:
            row["immutableReferences"][label] = {"fieldPresent": "immutableReferences" in value,
                                                 "value": value.get("immutableReferences")}
        rows.append(row)
    report = {"schema": "atp-v24-compiler-replay-mismatch-diagnostics-v1",
              "scope": "DIAGNOSTICS_ONLY_STRICT_FAILURE_NOT_UPGRADED", "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
              "inputs": before, "diagnosticRunner": record(Path(__file__).resolve()),
              "strictRunStatus": result["status"], "strictAllExact": comparison["allExact"], "modules": rows,
              "exactBytecodeAndRawMetadataAll16BothReferences": all(all(m[t]["fields"][f]["equal"] for t in ["retainedStatic", "mappedProduction"] for f in ["creation", "runtime", "rawMetadata"]) for m in comparison["modules"]),
              "allAbiDifferencesOnlyPermutationOfExactEntries": all(r[k]["sameExactEntriesWithMultiplicityIgnoringArrayOrder"] for r in rows for k in ["againstRetainedStaticAbi", "againstMappedProductionAbi"])}
    after = [record(p) for p in inputs]
    if before != after:
        raise ValueError("Preserved replay inputs changed during diagnostic read")
    report["inputsUnchanged"] = True
    destination = HERE / "diagnostics" / (folder.name + ".json")
    destination.parent.mkdir(exist_ok=True)
    with destination.open("xb") as stream:
        stream.write(json_bytes(report))
    print(json.dumps({"output": str(destination), "sha256": sha(destination.read_bytes()),
                      "bytecodeMetadataExact": report["exactBytecodeAndRawMetadataAll16BothReferences"],
                      "abiPermutationOnly": report["allAbiDifferencesOnlyPermutationOfExactEntries"]}, indent=2))


if __name__ == "__main__":
    main()
