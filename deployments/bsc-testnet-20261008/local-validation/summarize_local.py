"""Summarize completed local evidence without running tests or contacting RPC."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def read(name):
    return (HERE / name).read_text(encoding="utf-8-sig")


def artifact(name):
    path = HERE / name
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def python_result(prefix):
    log = read(prefix + ".log")
    result = re.search(r"Ran (\d+) tests in ([\d.]+)s", log)
    if not result:
        raise RuntimeError(prefix + " has no completed test summary")
    code = int(read(prefix + "-exit-code.txt").strip())
    return {"exitCode": code, "tests": int(result[1]), "seconds": float(result[2]),
            "passed": code == 0 and bool(re.search(r"^OK\s*$", log, re.M)),
            "evidence": artifact(prefix + ".log")}


config = json.loads(read("validation-config.json"))
bindings = json.loads(read("source-bindings.json"))
run = json.loads(read("run-start.json"))
log = read("forge-test-final.log")
total = re.search(r"Ran (\d+) test suites in (.+?): (\d+) tests passed, (\d+) failed, (\d+) skipped", log)
if not total:
    raise RuntimeError("Foundry has no completed full-suite summary")
suite_blocks = re.split(r"\nRan (\d+) tests? for ([^\r\n]+)\r?\n", log)
suites = []
for offset in range(1, len(suite_blocks), 3):
    declared, name, content = suite_blocks[offset:offset+3]
    result = re.search(r"Suite result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) skipped;", content)
    if not result:
        raise RuntimeError("Missing suite result: " + name)
    suites.append({"suite": name, "tests": int(declared), "passed": int(result[2]),
                   "failed": int(result[3]), "skipped": int(result[4]),
                   "cases": re.findall(r"^\[(?:PASS|FAIL[^]]*|SKIP)\] (.+)$", content, re.M)})
forge_exit = int(read("forge-final-exit-code.txt").strip())
metadata = python_result("python-metadata")
tooling = python_result("python-deployment-tooling")
changed = [row["path"] for row in bindings["files"]
           if hashlib.sha256((ROOT / row["path"]).read_bytes()).hexdigest() != row["sha256"]]
fmt_exit = int(read("forge-fmt-exit-code.txt").strip())
summary = {
    "schemaVersion": 1,
    "clientDate": "2026-10-08",
    "scope": config["scope"],
    "status": "PASS" if forge_exit == 0 and metadata["passed"] and tooling["passed"] and fmt_exit == 0 and not changed else "FAIL",
    "pass": forge_exit == 0 and metadata["passed"] and tooling["passed"] and fmt_exit == 0 and not changed,
    "validationMethod": "Executed current-source-verified cached bytecode; compiler metadata source keccak checked after CRLF-to-LF normalization only. Fresh isolated compilation was not used as test evidence.",
    "sourceCommit": bindings["sourceCommit"],
    "sourceFilesChangedDuringRun": changed,
    "startedAtUtc": run["startedAtUtc"],
    "completedAtUtc": datetime.now(timezone.utc).isoformat(),
    "configuration": config,
    "forge": {"exitCode": forge_exit, "pass": forge_exit == 0, "suites": int(total[1]), "duration": total[2],
              "passed": int(total[3]), "failed": int(total[4]), "skipped": int(total[5]),
              "total": int(total[3]) + int(total[4]) + int(total[5]),
              "suiteResults": suites, "evidence": artifact("forge-test-final.log")},
    "python": {"metadata": metadata, "deploymentTooling": tooling,
               "totalTests": metadata["tests"] + tooling["tests"]},
    "format": {"exitCode": fmt_exit, "pass": fmt_exit == 0, "evidence": artifact("forge-fmt.log")},
    "sourceBindings": artifact("source-bindings.json"),
    "artifactRestoration": artifact("artifact-restoration.json"),
    "invariantHandlerRestoration": artifact("invariant-handler-restoration.json"),
    "retainedInitialFailure": {"passed": 365, "failed": 2, "scope": "Invariant setup only: No contracts to fuzz, zero runs/calls, because handler cache artifact was ABI-only. Full current-source-verified handler restored before final rerun.",
                               "evidence": artifact("forge-test-restored-cache.log")},
    "notes": ["No protocol or user-owned source changed. ABI-only test cache entries were repaired reversibly from source-verified compiled artifacts, with original files backed up.",
              "Copied-cache retry requested another full compile and was cancelled; it is not a test result.",
              "Local EOA seller delegation tests do not exercise real EIP-7702 or Privy sponsorship."]
}
if len(suites) != summary["forge"]["suites"]:
    raise RuntimeError("Parsed suite count differs from Foundry total")
summary["keySuites"] = {name: next(row for row in suites if row["suite"].endswith(":" + contract))
    for name, contract in [("sellerDelegation", "AtomCoreSellerDelegationTest"),
                           ("awardAuthority", "ArbitrationAwardAuthorityTest"),
                           ("caseManager", "ArbitrationCaseManagerTest"),
                           ("invariants", "AssetConservationInvariantTest"),
                           ("soak", "ATPForkSoakTest")]}
(HERE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"status": summary["status"], "forge": {k:v for k,v in summary["forge"].items() if k != "suiteResults"},
                  "pythonTests": summary["python"]["totalTests"], "changedSources": changed}, indent=2))
