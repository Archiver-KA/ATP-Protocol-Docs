"""Revalidate completed, retained CI evidence without invoking Forge."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).resolve().parent / "ci-strength"
LANES = ("arbitration", "asset", "core", "delegation", "settlement", "invariant")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    bound = {}
    rows = []
    before = None
    names = set()
    for lane in LANES:
        path = EVIDENCE / (lane + ".run.json")
        record = json.loads(path.read_text(encoding="utf-8"))
        assert record["lane"] == lane
        assert record["status"] == "PASS" and record["exitCode"] == 0
        assert not record["changedSources"] and not record["validationProblems"]
        if before is None:
            before = record["sourceHashesBefore"]
        assert before == record["sourceHashesBefore"]
        bound[path.name] = digest(path)
        for kind in ("stdout", "stderr"):
            suffix = "json" if kind == "stdout" else "log"
            raw = EVIDENCE / f"{lane}.{kind}.{suffix}"
            assert digest(raw) == record[kind + "Sha256"]
            bound[raw.name] = digest(raw)
        output = json.loads((EVIDENCE / f"{lane}.stdout.json").read_text(encoding="utf-8"))
        observed = []
        for suite, results in output.items():
            for name, result in results["test_results"].items():
                observed.append((suite, name))
                assert result["status"] == "Success"
        assert set(observed) == {(x["suite"], x["test"]) for x in record["tests"]}
        for artifact in record["testArtifacts"]:
            archive = EVIDENCE / artifact["archive"]
            assert digest(archive) == artifact["archiveSha256"]
            assert hashlib.sha256(gzip.decompress(archive.read_bytes())).hexdigest() == artifact["artifactSha256"]
            bound[archive.name] = digest(archive)
        for test in record["tests"]:
            key = (test["suite"], test["test"])
            assert key not in names and test["status"] == "Success"
            names.add(key)
            detail = test["kind"]
            assert output[key[0]]["test_results"][key[1]]["kind"] == detail
            if key[1].startswith("testFuzz"):
                assert detail["Fuzz"]["runs"] == 5000
            else:
                assert key[1].startswith("invariant")
                assert detail["Invariant"]["runs"] == 1000
                assert detail["Invariant"]["calls"] == 500000
                assert detail["Invariant"]["reverts"] == 0
            rows.append({"lane": lane, "suite": key[0], "test": key[1], "kind": detail})
    current = {p.relative_to(ROOT).as_posix(): digest(p)
               for group in ("src", "lib", "test") for p in (ROOT / group).rglob("*.sol")}
    current.update({p: digest(ROOT / p) for p in ("foundry.toml", "remappings.txt")})
    assert current == before, "Source/config snapshot changed"
    fuzz = [x for x in rows if x["test"].startswith("testFuzz")]
    invariants = [x for x in rows if x["test"].startswith("invariant")]
    assert len(fuzz) == 10 and len(invariants) == 2
    declared = []
    for path in (ROOT / "test").rglob("*.sol"):
        for name in re.findall(r"function\s+((?:testFuzz|invariant)\w*)\s*\(", path.read_text(encoding="utf-8")):
            declared.append((path.relative_to(ROOT).as_posix(), name))
    assert set(declared) == {(x["suite"].split(":")[0], x["test"].split("(")[0]) for x in rows}
    result = {
        "status": "PASS_WITHIN_STATED_SCOPE",
        "validatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "validatorSha256": digest(Path(__file__)),
        "runnerSha256AtValidation": digest(Path(__file__).with_name("run_ci_strength.py")),
        "sourceFileCount": len(current), "evidenceHashes": bound,
        "fuzzTests": len(fuzz), "runsPerFuzzTest": 5000,
        "invariants": len(invariants), "runsPerInvariant": 1000,
        "callsPerInvariant": 500000, "revertsPerInvariant": 0,
        "tests": rows,
        "limits": [
            "Finite randomized executions; not a formal proof or an exhaustive input space.",
            "The two invariants cover AssetRegistry inventory and config open-lock counters only.",
            "Both invariant checks use the same seed and report the same action metrics; do not describe their sum as one million distinct sequences.",
            "The prior 328 default unit tests were not rerun by this CI-only campaign.",
            "Runner hash captured at validation; per-lane records bind source/config and outputs at execution.",
        ],
    }
    target = EVIDENCE / "summary.json"
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("status", "sourceFileCount", "fuzzTests", "invariants", "callsPerInvariant", "revertsPerInvariant")}))
    print("summarySha256", digest(target))


if __name__ == "__main__":
    main()
