"""Recheck generated F24-0 map and bind the recorded checker tests; no proofs run."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

import build_source_map as subject


def main():
    started = datetime.now(timezone.utc).isoformat()
    mapped = subject.build_map()
    folder = Path(__file__).resolve().parent
    expected = {"source-abi-map.json": subject.encoded(mapped), "entrypoints.csv": subject.render_csv(mapped)}
    for name, raw in expected.items():
        subject.require((folder / name).read_bytes() == raw, f"Generated output missing/stale: {name}")
    tests = json.loads((folder / "checker-tests.json").read_bytes())
    subject.require(tests["passed"] and tests["testsRun"] == 16 and tests["failures"] == tests["errors"] == 0, "Checker tests are incomplete or failed")
    for binding in tests["bindings"]:
        subject.require(subject.record(binding["path"])["sha256"] == binding["sha256"], f"Checker test binding changed: {binding['path']}")
    markdown = (folder / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)]+)\)", markdown)
    for target in links:
        path = (folder / target.split("#", 1)[0]).resolve()
        # The report itself is created below on the first successful run.
        subject.require(path.is_relative_to(subject.ROOT) and (path.is_file() or path == folder / "verification.json"), f"Broken/outside-workspace README link: {target}")
    names = ["baseline.json", "build_source_map.py", "mapping_policy.py", "test_source_map.py", "verify_package.py",
             "README.md", "source-abi-map.json", "entrypoints.csv", "checker-tests.json", "checker-tests.log"]
    report = {"schema": "atp-v24-source-map-package-verification-v1", "status": "PACKAGE_BINDINGS_VALID_NOT_PROTOCOL_PROOF",
              "startedAtUtc": started, "finishedAtUtc": datetime.now(timezone.utc).isoformat(),
              "counts": mapped["counts"], "recordedCheckerTestsVerified": tests["testsRun"], "readmeLinksVerified": len(links),
              "files": [subject.record((folder / name).relative_to(subject.ROOT).as_posix()) for name in names],
              "scope": "Reproduced structural map and verified recorded checker test/file bindings. No compiler, Solidity tests, model checker, symbolic proof or deployment was run."}
    (folder / "verification.json").write_bytes(subject.encoded(report))
    for target in links:
        subject.require((folder / target.split("#", 1)[0]).is_file(), f"README target missing after report write: {target}")
    print(json.dumps({"status": report["status"], "counts": mapped["counts"], "checkerTests": tests["testsRun"],
                      "verification": str((folder / "verification.json").relative_to(subject.ROOT)).replace("\\", "/")}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, FileNotFoundError) as error:
        print(f"SOURCE_MAP_PACKAGE_CHECK_FAILED: {error}", file=sys.stderr)
        raise SystemExit(1)
