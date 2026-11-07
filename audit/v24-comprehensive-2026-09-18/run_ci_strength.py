"""Serial CI-profile fuzz/invariant campaign; preserves prior default evidence."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "ci-strength"
LANES = ["arbitration", "asset", "core", "delegation", "settlement", "invariant"]


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    paths = [ROOT / "foundry.toml", ROOT / "remappings.txt"]
    for directory in ("src", "lib", "test"):
        paths.extend(sorted((ROOT / directory).rglob("*.sol")))
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}


def main():
    OUT.mkdir(exist_ok=True)
    selected = sys.argv[1:] or LANES
    assert all(x in LANES for x in selected)
    for lane in selected:
        if (OUT / (lane + ".run.json")).exists() or (OUT / (lane + ".stdout.json")).exists():
            raise RuntimeError("Evidence exists for " + lane + "; inspect instead of overwriting")
    before = sources()
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "APPDATA",
        "LOCALAPPDATA", "PROGRAMDATA", "SVM_HOME", "CARGO_HOME", "RUSTUP_HOME", "COMSPEC",
        "HOMEDRIVE", "HOMEPATH", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
    }}
    env.update(FOUNDRY_PROFILE="ci", FOUNDRY_OUT=str(ROOT / ".audit-tools/v24-ci-out"),
               FOUNDRY_CACHE_PATH=str(ROOT / ".audit-tools/v24-ci-cache"), DO_NOT_TRACK="1")
    seed = "0x" + "00" * 28 + "24091801"
    progress = OUT / "progress.jsonl"
    for lane in selected:
        env["FOUNDRY_TEST"] = "test/" + lane
        command = ["forge", "test", "--offline", "--skip", "script", "--json",
                   "--match-test", "^(testFuzz|invariant)", "--fuzz-seed", seed]
        stdout = OUT / (lane + ".stdout.json")
        stderr = OUT / (lane + ".stderr.log")
        record = {"lane": lane, "startedAtUtc": now(), "command": command,
                  "profile": "ci", "testPath": env["FOUNDRY_TEST"], "sourceHashesBefore": before,
                  "scope": "Existing production-import fuzz and AssetRegistry invariant tests; not whole-protocol formal proof"}
        started = time.monotonic()
        with stdout.open("wb") as out, stderr.open("wb") as err:
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=out, stderr=err)
            with progress.open("a", encoding="utf-8") as log:
                log.write(json.dumps({"lane": lane, "state": "RUNNING", "pid": process.pid, "at": now()}) + "\n")
            print("START", lane, "pid", process.pid, flush=True)
            code = process.wait()
        record.update(exitCode=code, endedAtUtc=now(), seconds=round(time.monotonic() - started, 2),
                      stdoutSha256=sha(stdout), stderrSha256=sha(stderr))
        record["changedSources"] = [p for p, h in before.items() if not (ROOT / p).exists() or sha(ROOT / p) != h]
        records, saved, problems = [], [], []
        if code == 0:
            data = json.loads(stdout.read_text(encoding="utf-8"))
            for suite, result in data.items():
                src, contract = suite.rsplit(":", 1)
                artifact = ROOT / ".audit-tools/v24-ci-out" / Path(src).name / (contract + ".json")
                raw = artifact.read_bytes()
                target = OUT / (lane + "-" + contract + ".json.gz")
                target.write_bytes(gzip.compress(raw, mtime=0))
                saved.append({"suite": suite, "archive": target.name, "archiveSha256": sha(target),
                              "artifactSha256": hashlib.sha256(raw).hexdigest()})
                for name, test in result.get("test_results", {}).items():
                    item = {"suite": suite, "test": name, "status": test["status"], "kind": test["kind"],
                            "reason": test.get("reason"), "counterexample": test.get("counterexample")}
                    records.append(item)
                    if test["status"] != "Success":
                        problems.append(name + ": failed")
                    if name.startswith("testFuzz") and test["kind"].get("Fuzz", {}).get("runs") != 5000:
                        problems.append(name + ": wrong fuzz run count")
                    if name.startswith("invariant"):
                        detail = test["kind"].get("Invariant", {})
                        if detail.get("runs") != 1000 or detail.get("calls") != 500000 or detail.get("reverts") != 0:
                            problems.append(name + ": invariant workload/reverts mismatch")
            if not records:
                problems.append("No matching tests executed")
        record.update(tests=records, testArtifacts=saved, validationProblems=problems)
        record["status"] = "PASS" if code == 0 and not record["changedSources"] and not problems else "FAIL"
        (OUT / (lane + ".run.json")).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        with progress.open("a", encoding="utf-8") as log:
            log.write(json.dumps({"lane": lane, "state": record["status"], "at": now(), "tests": len(records)}) + "\n")
        print("END", lane, record["status"], "tests", len(records), "seconds", record["seconds"], flush=True)
        if record["status"] != "PASS":
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
