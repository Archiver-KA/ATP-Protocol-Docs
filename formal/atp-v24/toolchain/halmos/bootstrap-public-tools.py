"""Download pinned public Linux tools only; no repository data is transmitted."""
from __future__ import annotations

import hashlib
import json
import shutil
import tarfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
TOOLS = ROOT / ".audit-tools/halmos-v24-tools"
DOWNLOADS = ROOT / ".audit-tools/halmos-v24-downloads"
EVIDENCE = Path(__file__).resolve().parent
ASSETS = [
    {
        "name": "uv-0.12.16-linux-amd64.tar.gz",
        "url": "https://github.com/astral-sh/uv/releases/download/0.12.16/uv-x86_64-unknown-linux-gnu.tar.gz",
        "sha256": "8e5c6e5523dffc2dcf615bd995554c84c9feb4e577808a3fb8698a639d3f8d9c",
        "members": {"uv-x86_64-unknown-linux-gnu/uv": "uv"},
    },
    {
        "name": "foundry-v1.5.1-linux-amd64.tar.gz",
        "url": "https://github.com/foundry-rs/foundry/releases/download/v1.5.1/foundry_v1.5.1_linux_amd64.tar.gz",
        "sha256": "73640b01bd9ed29fdb4965085099371f8cf0dbbec3e2086cf54564efc4dcfe88",
        "members": {"forge": "forge"},
    },
    {
        "name": "solc-linux-amd64-v0.8.24+commit.e11b9ed9",
        "url": "https://raw.githubusercontent.com/ethereum/solc-bin/gh-pages/linux-amd64/solc-linux-amd64-v0.8.24+commit.e11b9ed9",
        "sha256": "fb03a29a517452b9f12bcf459ef37d0a543765bb3bbc911e70a87d6a37c30d5f",
        "output": "solc-0.8.24",
    },
]


def digest(path: Path) -> str:
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()


def main() -> None:
    TOOLS.mkdir(parents=True, exist_ok=True)
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    artifacts = []
    for asset in ASSETS:
        archive = DOWNLOADS / asset["name"]
        if not archive.exists():
            with urllib.request.urlopen(asset["url"]) as response, archive.open("wb") as output:
                shutil.copyfileobj(response, output)
        if digest(archive) != asset["sha256"]:
            raise RuntimeError(f"Checksum mismatch: {archive.name}")
        outputs = []
        if "members" in asset:
            with tarfile.open(archive, "r:gz") as tar:
                for member_name, target_name in asset["members"].items():
                    member = tar.getmember(member_name)
                    if not member.isfile():
                        raise RuntimeError(f"Archive member is not a file: {member_name}")
                    target = TOOLS / target_name
                    with tar.extractfile(member) as source, target.open("wb") as dest:
                        shutil.copyfileobj(source, dest)
                    outputs.append({"path": target.relative_to(ROOT).as_posix(), "sha256": digest(target)})
        else:
            target = TOOLS / asset["output"]
            shutil.copyfile(archive, target)
            outputs.append({"path": target.relative_to(ROOT).as_posix(), "sha256": digest(target)})
        artifacts.append({**asset, "sizeBytes": archive.stat().st_size, "outputs": outputs})
        print(f"VERIFIED {asset['name']}", flush=True)
    (EVIDENCE / "public-artifacts.json").write_text(
        json.dumps({"generatedAt": datetime.now(timezone.utc).isoformat(), "artifacts": artifacts}, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
