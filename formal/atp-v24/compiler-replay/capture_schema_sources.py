"""Acquire public, version-specific schema/driver sources; never invokes compilation."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import urllib.request

HERE = Path(__file__).resolve().parent
SOURCES = {
    "StandardCompiler-v0.8.24.cpp": "https://raw.githubusercontent.com/ethereum/solidity/v0.8.24/libsolidity/interface/StandardCompiler.cpp",
    "foundry-b0a9dd9-Cargo.lock": "https://raw.githubusercontent.com/foundry-rs/foundry/b0a9dd9ceda36f63e2326ce530c10e6916f4b8a2/Cargo.lock",
    "foundry-compilers-v0.19.6-solc-mod.rs": "https://raw.githubusercontent.com/foundry-rs/compilers/v0.19.6/crates/compilers/src/compilers/solc/mod.rs",
    "foundry-compilers-v0.19.6-solc-compiler.rs": "https://raw.githubusercontent.com/foundry-rs/compilers/v0.19.6/crates/compilers/src/compilers/solc/compiler.rs",
}


def main():
    folder = HERE / "schema-sources"
    folder.mkdir(exist_ok=False)
    records = []
    for name, url in SOURCES.items():
        with urllib.request.urlopen(url, timeout=30) as response:
            raw = response.read()
            final_url = response.geturl()
            status = response.status
        (folder / name).write_bytes(raw)
        records.append({"file": name, "url": url, "finalUrl": final_url, "status": status,
                        "retrievedAtUtc": datetime.now(timezone.utc).isoformat(),
                        "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)})
    forge = Path(shutil.which("forge"))
    version = subprocess.run([str(forge), "--version"], capture_output=True, check=True)
    (folder / "installed-forge-version.stdout").write_bytes(version.stdout)
    report = {"schema": "atp-v24-schema-source-retrieval-v1", "publicSources": records,
              "installedForge": {"path": str(forge), "sha256": hashlib.sha256(forge.read_bytes()).hexdigest(),
                                 "versionStdoutSha256": hashlib.sha256(version.stdout).hexdigest(),
                                 "version": version.stdout.decode()},
              "limitation": "Version-identified published source inspection; not a reproducible-build proof of the installed Forge binary."}
    (folder / "retrieval.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
