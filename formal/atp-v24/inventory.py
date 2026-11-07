"""Read-only formal inventory. This does not compile, execute tests, or prove claims."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    old_path = ROOT / "formal/atp-candidate/manifest/candidate-source-manifest.sha256"
    old = {}
    for line in old_path.read_text(encoding="utf-8-sig").splitlines():
        digest, relative = line.split(None, 1)
        old[relative.strip().replace("\\", "/")] = digest.lower()
    changed, unchanged, missing = [], [], []
    for relative, digest in old.items():
        path = ROOT / relative
        if not path.is_file():
            missing.append(relative)
        elif sha(path) == digest:
            unchanged.append(relative)
        else:
            changed.append(relative)
    production = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.sol"))
    verification_path = ROOT / "audit/results/v2.4-ra-2026-09-18-verification.json"
    verification = json.loads(verification_path.read_text(encoding="utf-8"))
    current_mutators = []
    artifacts = []
    for module in verification["modules"]:
        record = module["artifact"]
        path = ROOT / record["path"]
        if sha(path) != record["sha256"]:
            raise ValueError(f"Current artifact differs from v2.4 execution manifest: {path}")
        artifact = json.loads(path.read_text(encoding="utf-8"))
        artifacts.append({"module": module["module"], "path": record["path"], "sha256": sha(path)})
        for entry in artifact["abi"]:
            if entry["type"] != "function" or entry["stateMutability"] in ("view", "pure"):
                continue
            signature = entry["name"] + "(" + ",".join(item["type"] for item in entry["inputs"]) + ")"
            current_mutators.append({"contract": module["module"], "signature": signature, "inputs": entry["inputs"], "outputs": entry["outputs"], "stateMutability": entry["stateMutability"]})
    old_entrypoint_path = ROOT / "formal/atp-candidate/refinement/entrypoints.csv"
    old_entrypoints = list(csv.DictReader(old_entrypoint_path.open(encoding="utf-8-sig", newline="")))
    old_keys = {(item["contract"], item["signature"]) for item in old_entrypoints}
    current_keys = {(item["contract"], item["signature"]) for item in current_mutators}
    harnesses = []
    for folder in ("tests/formal", "tests/formal-peripheral"):
        for path in sorted((ROOT / folder).glob("*.sol")):
            content = path.read_text(encoding="utf-8-sig")
            harnesses.append({"path": path.relative_to(ROOT).as_posix(), "sha256": sha(path), "checks": re.findall(r"function\s+(check_\w+)\s*\(", content), "productionImports": re.findall(r'import\s+.*?from\s+"([^"]*src/[^"]+)"', content), "executionStatus": "NOT_RUN_FOR_V24_BY_THIS_INVENTORY"})
    def short(items):
        return [{"contract": contract, "signature": signature} for contract, signature in sorted(items)]
    result = {
        "schema": "atp-v24-formal-inventory-v1",
        "createdAtUtc": datetime.now(timezone.utc).isoformat(),
        "claim": "INVENTORY_ONLY_NOT_FORMAL_PROOF",
        "scriptSha256": sha(Path(__file__)),
        "historicalSourceManifest": {"path": old_path.relative_to(ROOT).as_posix(), "sha256": sha(old_path), "entries": len(old), "changed": changed, "unchanged": unchanged, "missing": missing},
        "currentProductionSources": [{"path": path, "sha256": sha(ROOT / path), "presentInHistoricalManifest": path in old, "sameBytesAsHistoricalManifest": path in unchanged} for path in production],
        "newProductionPaths": [path for path in production if path not in old],
        "currentVerificationManifest": {"path": verification_path.relative_to(ROOT).as_posix(), "sha256": sha(verification_path)},
        "currentArtifactBindings": artifacts,
        "mutatingEntrypoints": current_mutators,
        "historicalMutatingEntrypoints": {"path": old_entrypoint_path.relative_to(ROOT).as_posix(), "sha256": sha(old_entrypoint_path), "rows": len(old_entrypoints)},
        "newOrChangedMutatorSignatures": short(current_keys - old_keys),
        "historicalMutatorSignaturesAbsentFromCurrentSelectedModules": short(old_keys - current_keys),
        "signatureComparisonLimit": "Tuple components are retained in current ABI records but historical tuple signatures do not retain them. Name-level overlap does not imply ABI or semantic equivalence. Current selection includes SIN and excludes historical-only ResolutionManager.",
        "harnesses": harnesses,
        "validationScope": "Raw file hashes and existing v2.4 artifact envelope hashes were checked. No compilation, symbolic execution, model checking, compiler replay, deployment readback or proof is performed."
    }
    destination = OUT / "inventory-2026-09-18.json"
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"historicalEntries": len(old), "changed": len(changed), "missing": len(missing), "unchanged": len(unchanged), "productionSources": len(production), "productionChanged": len(set(production) & set(changed)), "productionUnchanged": len(set(production) & set(unchanged)), "newProductionPaths": result["newProductionPaths"], "selectedModules": len(artifacts), "currentMutators": len(current_mutators), "oldMutators": len(old_entrypoints), "newOrChangedMutators": len(current_keys - old_keys), "removedMutators": len(old_keys - current_keys), "harnesses": len(harnesses), "checkFunctions": sum(len(item["checks"]) for item in harnesses), "resultSha256": sha(destination)}, indent=2))


if __name__ == "__main__":
    main()
