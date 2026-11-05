"""Restore the invariant handler after the same current-source verification as its test."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
source = ROOT / ".audit-tools/v24-ci-out/AssetConservationInvariant.t.sol/AssetRegistryHandler.json"
target = ROOT / "out/AssetConservationInvariant.t.sol/AssetRegistryHandler.json"
backup = HERE / "abi-only-artifact-backup/AssetConservationInvariant.t.sol/AssetRegistryHandler.json"
manifest = HERE / "invariant-handler-restoration.json"
cast = Path(shutil.which("cast")).resolve()
if backup.exists() or manifest.exists():
    raise RuntimeError("Existing handler repair evidence")
raw = source.read_bytes()
artifact = json.loads(raw)
metadata = artifact["metadata"]
if isinstance(metadata, str):
    metadata = json.loads(metadata)
settings = metadata["settings"]
assert metadata["compiler"]["version"] == "0.8.24+commit.e11b9ed9"
assert settings["optimizer"] == {"enabled": True, "runs": 500}
assert settings["viaIR"] is True and settings["evmVersion"] == "cancun"
assert settings["metadata"]["bytecodeHash"] == "ipfs" and not settings["libraries"]
assert settings["compilationTarget"] == {"test/invariant/AssetConservationInvariant.t.sol": "AssetRegistryHandler"}
assert len(artifact["bytecode"]["object"]) > 10 and not artifact["bytecode"]["linkReferences"]
sources = []
for name, expected in metadata["sources"].items():
    path = (ROOT / name).resolve()
    assert path.is_relative_to(ROOT)
    original = path.read_bytes()
    normalized = original.replace(b"\r\n", b"\n")
    hashed = subprocess.run([str(cast), "keccak"], input="0x" + normalized.hex(),
                            capture_output=True, text=True, check=True, timeout=30).stdout.strip().lower()
    assert hashed == expected["keccak256"].lower(), name
    sources.append({"path": name, "keccak256": hashed,
                    "rawSHA256": hashlib.sha256(original).hexdigest(),
                    "normalizedSHA256": hashlib.sha256(normalized).hexdigest()})
before = target.read_bytes()
assert json.loads(before).get("bytecode", {}).get("object") in (None, "", "0x")
backup.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(target, backup)
target.write_bytes(raw)
assert target.read_bytes() == raw
result = {"schemaVersion": 1, "status": "RESTORED_AFTER_CURRENT_SOURCE_VERIFICATION",
          "normalization": "CRLF to LF only; all other bytes unchanged",
          "sourceArtifact": str(source.relative_to(ROOT)).replace("\\", "/"),
          "artifactSHA256": hashlib.sha256(raw).hexdigest(),
          "destination": str(target.relative_to(ROOT)).replace("\\", "/"),
          "originalABIOnlySHA256": hashlib.sha256(before).hexdigest(),
          "backup": str(backup.relative_to(ROOT)).replace("\\", "/"),
          "compiler": metadata["compiler"], "settings": settings, "sources": sources}
manifest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"restored": result["destination"], "verifiedSources": len(sources)}, indent=2))
