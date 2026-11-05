"""Restore ABI-only test cache entries only after matching all current source hashes."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CAST = Path(shutil.which("cast")).resolve()
BACKUP = HERE / "abi-only-artifact-backup"
MANIFEST = HERE / "artifact-restoration.json"
hash_cache = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_hash(name):
    path = (ROOT / name).resolve()
    if not path.is_relative_to(ROOT):
        raise RuntimeError("Source outside workspace: " + name)
    key = str(path)
    if key not in hash_cache:
        raw = path.read_bytes()
        normalized = raw.replace(b"\r\n", b"\n")
        run = subprocess.run([str(CAST), "keccak"], input="0x" + normalized.hex(),
                             capture_output=True, text=True, check=True, timeout=30)
        digest = run.stdout.strip().lower()
        if not digest.startswith("0x") or len(digest) != 66:
            raise RuntimeError("Invalid local keccak output")
        hash_cache[key] = {"path": str(path.relative_to(ROOT)).replace("\\", "/"),
                           "rawSHA256": sha(raw), "normalizedSHA256": sha(normalized),
                           "keccak256": digest}
    return hash_cache[key]


if MANIFEST.exists() or BACKUP.exists():
    raise RuntimeError("Cache repair evidence already exists; do not overwrite")
restorations = []
for run_path in sorted((ROOT / ".audit-tools").glob("v24-*.run.json")):
    historical = json.loads(run_path.read_text(encoding="utf-8-sig"))
    for row in historical.get("testArtifacts", []):
        archive = ROOT / row["artifact"]
        packed = archive.read_bytes()
        raw = gzip.decompress(packed)
        if sha(packed) != row["archiveSha256"] or sha(raw) != row["artifactSha256"]:
            raise RuntimeError("Historical artifact integrity mismatch: " + str(archive))
        artifact = json.loads(raw)
        metadata = artifact["metadata"]
        if isinstance(metadata, str):
            metadata = json.loads(metadata)
        settings = metadata["settings"]
        if metadata["compiler"]["version"] != "0.8.24+commit.e11b9ed9":
            raise RuntimeError("Unexpected compiler")
        if settings["optimizer"] != {"enabled": True, "runs": 500}:
            raise RuntimeError("Unexpected optimizer")
        if settings.get("viaIR") is not True or settings.get("evmVersion") != "cancun":
            raise RuntimeError("Unexpected compiler pipeline/target")
        if settings.get("metadata", {}).get("bytecodeHash") != "ipfs" or settings.get("libraries"):
            raise RuntimeError("Unexpected metadata or libraries")
        source, contract = row["suite"].rsplit(":", 1)
        if settings["compilationTarget"] != {source: contract}:
            raise RuntimeError("Compilation target mismatch")
        verified = []
        for name, expected in metadata["sources"].items():
            actual = source_hash(name)
            if actual["keccak256"] != expected["keccak256"].lower():
                raise RuntimeError("Current source differs: " + name + " for " + row["suite"])
            verified.append(actual)
        bytecode = artifact["bytecode"]["object"]
        if len(bytecode) < 10 or artifact["bytecode"].get("linkReferences"):
            raise RuntimeError("Missing or unlinked bytecode")
        destination = ROOT / "out" / Path(source).name / (contract + ".json")
        before = destination.read_bytes()
        before_artifact = json.loads(before)
        if before_artifact.get("bytecode", {}).get("object") not in (None, "", "0x"):
            raise RuntimeError("Refusing to replace an existing full artifact: " + str(destination))
        restorations.append({"suite": row["suite"], "archive": row["artifact"],
                             "archiveSHA256": sha(packed), "artifactSHA256": sha(raw),
                             "historicalRun": str(run_path.relative_to(ROOT)).replace("\\", "/"),
                             "historicalRunSHA256": sha(run_path.read_bytes()),
                             "destination": str(destination.relative_to(ROOT)).replace("\\", "/"),
                             "originalABIOnlySHA256": sha(before), "sources": verified,
                             "compiler": metadata["compiler"], "settings": settings})
if len(restorations) != 23:
    raise RuntimeError("Expected 23 pre-existing suites, found " + str(len(restorations)))
BACKUP.mkdir()
for row in restorations:
    destination = ROOT / row["destination"]
    backup = BACKUP / destination.parent.name / destination.name
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(destination, backup)
    destination.write_bytes(gzip.decompress((ROOT / row["archive"]).read_bytes()))
    row["backup"] = str(backup.relative_to(ROOT)).replace("\\", "/")
    if sha(destination.read_bytes()) != row["artifactSHA256"]:
        raise RuntimeError("Restored file verification failed")
MANIFEST.write_text(json.dumps({"schemaVersion": 1, "status": "RESTORED_AFTER_CURRENT_SOURCE_VERIFICATION",
    "normalization": "CRLF to LF only; all other bytes unchanged", "uniqueSources": len(hash_cache),
    "restoredArtifacts": len(restorations), "castPath": str(CAST), "castSHA256": sha(CAST.read_bytes()),
    "restorations": restorations}, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"restoredArtifacts": len(restorations), "uniqueSources": len(hash_cache),
                  "manifest": str(MANIFEST)}, indent=2))
