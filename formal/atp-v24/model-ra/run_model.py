"""Private, bounded NuSMV execution; finite model evidence, not Solidity proof."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BINARY = Path("C:/ATPFormalTools/NuSMV-2.7.0-executable")
PINNED_BINARY_SHA = "73abf81cd9d49dbfe7d42c67001d33b6df0bb4b31fe68160a2b1804e95803743"

MUTATIONS = {
    "mixed_at_tn": ("mixed_time_gate := clock < 2;", "mixed_time_gate := clock <= 2;", ["P_MIXED_TIMESTAMP_CUTOFF"]),
    "award_before_tf": ("award_time_gate := clock >= 5;", "award_time_gate := clock >= 4;", ["P_AWARD_TIMESTAMP_CUTOFF"]),
    "duplicate_award_signer": ("award_quorum_gate := correct_quorum;", "award_quorum_gate := first_member & second_member & first_signature_valid & second_signature_valid & canonical_proof;", ["P_AWARD_EXACT_QUORUM"]),
    "one_award_signature": ("award_quorum_gate := correct_quorum;", "award_quorum_gate := first_member & second_member & first != second & first_signature_valid & canonical_proof;", ["P_AWARD_EXACT_QUORUM"]),
    "outsider_award_signer": ("award_quorum_gate := correct_quorum;", "award_quorum_gate := first != second & first_signature_valid & second_signature_valid & canonical_proof;", ["P_AWARD_EXACT_QUORUM"]),
    "noncanonical_award_proof": ("award_quorum_gate := correct_quorum;", "award_quorum_gate := first_member & second_member & first != second & first_signature_valid & second_signature_valid;", ["P_AWARD_EXACT_QUORUM"]),
    "expiry_inclusive": ("expiry_gate := expiry = FUTURE;", "expiry_gate := expiry != PAST;", ["P_EXPIRY_STRICT"]),
    "mixed_wrong_submitter": ("mixed_caller_gate := actor = EXECUTOR;", "mixed_caller_gate := TRUE;", ["P_EXACT_CALLERS"]),
    "wrong_consensus_coalition": ("consensus_coalition_gate := exact_coalition;", "consensus_coalition_gate := TRUE;", ["P_CONSENSUS_EXACT_PAIR"]),
    "signed_award_priority": ("bs_priority_gate := TRUE;", "bs_priority_gate := !offchain_award;", ["P_BS_REMAINS_AVAILABLE", "W_BS_BEATS_OFFCHAIN_AWARD"]),
    "filing_vetoes_award": ("award_filing_gate := TRUE;", "award_filing_gate := attested;", ["P_AWARD_AVAILABLE_FROM_TF", "W_AWARD_TF_STALE_NO_FILING"]),
    "timeout_synthesizes_payout": ("synthetic_timeout := FALSE;", "synthetic_timeout := action = TIMEOUT & core = DISPUTED & clock >= 5 & external_ok;", ["P_TIMEOUT_NO_DISPUTE_PAYOUT"]),
    "failed_settlement_consumes_case": ("leaked_case_consumption := FALSE;", "leaked_case_consumption := (consensus_allowed | award_allowed) & !external_ok;", ["P_REVERT_STORAGE_STUTTER", "P_CORE_CASE_PAIR"]),
    "refinalization": ("consume_core_gate := core = DISPUTED;\n  consume_phase_gate := live;", "consume_core_gate := core = DISPUTED | core = FINALIZED;\n  consume_phase_gate := live | phase = CONSUMED;", ["P_FINALITY_AT_MOST_ONCE", "P_TERMINAL_IMMUTABLE"]),
    "award_omits_advance_trace": ("award_commit & phase = NEGOTIATION : 2;", "award_commit & phase = NEGOTIATION : 1;", ["P_AWARD_AUTO_ADVANCE_TRACE"]),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_record(path: Path) -> dict:
    data = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "bytes": len(data), "sha256": sha(data)}


def source_snapshot() -> dict:
    return {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in sorted((ROOT / "src").rglob("*.sol"))}


def wsl_path(path: Path) -> str:
    absolute = path.resolve().as_posix()
    if not absolute.startswith("C:/"):
        raise ValueError("Runner only maps reviewed C: workspace paths")
    return "/mnt/c/" + absolute[3:]


def execute(label: str, model: bytes, expected_false: list[str], base: Path, start_sources: dict) -> dict:
    folder = base / label
    folder.mkdir()
    model_path = folder / "input.smv"
    model_path.write_bytes(model)
    properties = re.findall(r"^CTLSPEC NAME ([A-Z0-9_]+) := (.+)$", model.decode(), re.M)
    if not properties or len({name for name, _ in properties}) != len(properties):
        raise ValueError("Missing or duplicate property names")
    checks_dir = folder / "checks"
    checks_dir.mkdir()
    commands = [f"read_model -i {wsl_path(model_path)}", "go", "check_fsm"]
    commands.extend(f"check_ctlspec -P {name} -o {wsl_path(checks_dir / (name + '.txt'))}" for name, _ in properties)
    commands.extend(["show_property", "print_reachable_states", "quit"])
    commands_path = folder / "commands.txt"
    commands_path.write_text("\n".join(commands) + "\n", encoding="utf-8")
    command = [
        "wsl.exe", "-d", "Ubuntu", "--exec", "/usr/bin/env", "-i", "PATH=/usr/bin:/bin",
        "/usr/bin/unshare", "-Urn", "/usr/bin/timeout", "--signal=TERM", "--kill-after=5s", "180s",
        "/usr/bin/prlimit", "--as=805306368", "--cpu=180", "--",
        wsl_path(BINARY), "-s", "-dynamic", "-source", wsl_path(commands_path),
    ]
    started = datetime.now(timezone.utc).isoformat()
    (folder / "started.json").write_text(json.dumps({"startedAtUtc": started, "command": command}, indent=2) + "\n")
    with (folder / "stdout.txt").open("wb") as out, (folder / "stderr.txt").open("wb") as err:
        completed = subprocess.run(command, stdout=out, stderr=err, check=False)
    text = (folder / "stdout.txt").read_text(encoding="utf-8", errors="replace")
    stderr = (folder / "stderr.txt").read_text(encoding="utf-8", errors="replace")
    results = {}
    check_records = []
    check_texts = []
    for name, formula in properties:
        path = checks_dir / (name + ".txt")
        if not path.is_file():
            continue
        check_text = path.read_text(encoding="utf-8", errors="replace")
        check_texts.append(check_text)
        verdicts = re.findall(r"^-- specification (.*?)\s+is (true|false)\s*$", check_text, re.M)
        if len(verdicts) == 1:
            results[name] = verdicts[0][1] == "true"
        check_records.append({"name": name, "formula": formula, "invocation": f"check_ctlspec -P {name}", "file": file_record(path), "verdictCount": len(verdicts), "counterexampleTracePresent": "Trace Type: Counterexample" in check_text})
    expected_names = {name for name, _ in properties}
    complete = set(results) == expected_names and len(check_records) == len(properties)
    source_unchanged = source_snapshot() == start_sources
    errors = [line for line in (text + "\n" + stderr + "\n" + "\n".join(check_texts)).splitlines() if re.search(r"(?i)(syntax error|type error|out of memory|cannot allocate|aborting|segmentation fault|unsupported|^file .*line )", line)]
    false_names = sorted(name for name, passed in results.items() if not passed)
    total_transition_relation = "The transition relation is total" in text
    valid_run = completed.returncode == 0 and complete and not errors and source_unchanged and total_transition_relation
    disposition = "MODEL_CHECKED_FINITE" if valid_run and not expected_false and not false_names else "FAILED_OR_INCOMPLETE"
    expected_traces = all(any(row["name"] == name and row["counterexampleTracePresent"] for row in check_records) for name in expected_false)
    if expected_false and valid_run and all(results.get(name) is False for name in expected_false) and expected_traces:
        disposition = "MODEL_MUTANT_KILLED"
    record = {
        "label": label, "startedAtUtc": started, "endedAtUtc": datetime.now(timezone.utc).isoformat(),
        "command": command, "exitCode": completed.returncode,
        "privacy": {"environmentCleared": True, "networkNamespace": "unshare -Urn", "sourceUpload": False, "newUserNamespace": True},
        "limits": {"addressSpaceBytes": 805306368, "wallSeconds": 180, "cpuSeconds": 180},
        "binarySha256": PINNED_BINARY_SHA, "propertiesExpected": len(properties),
        "runnerSnapshotSha256": sha((base / "runner_snapshot.py").read_bytes()),
        "verdictsCompleteAndUniquelyNamed": complete, "sourceSnapshotUnchanged": source_unchanged,
        "transitionRelationTotal": total_transition_relation,
        "reachableStateOutput": [line.strip() for line in text.splitlines() if "reachable states" in line.lower() or "system diameter" in line.lower()],
        "results": results, "falseProperties": false_names, "expectedFalseProperties": expected_false,
        "toolErrors": errors, "expectedCounterexampleTracesPresent": expected_traces,
        "propertyRecords": check_records,
        "status": disposition,
        "files": [file_record(folder / name) for name in ("input.smv", "commands.txt", "stdout.txt", "stderr.txt", "started.json")],
    }
    (folder / "result.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"label": label, "exitCode": completed.returncode, "status": disposition, "verdicts": len(results), "false": false_names, "directory": str(folder)}, ensure_ascii=True), flush=True)
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mutants", action="store_true")
    parser.add_argument("--only", choices=list(MUTATIONS))
    args = parser.parse_args()
    if sha(BINARY.read_bytes()) != PINNED_BINARY_SHA:
        raise ValueError("Pinned NuSMV binary hash mismatch")
    baseline = (HERE / "atp_ra.smv").read_bytes()
    sources = source_snapshot()
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    base = HERE / "evidence" / timestamp
    base.mkdir(parents=True)
    (base / "runner_snapshot.py").write_bytes(Path(__file__).read_bytes())
    (base / "source-start.json").write_text(json.dumps(sources, indent=2) + "\n")
    records = []
    if not args.only:
        records.append(execute("baseline", baseline, [], base, sources))
        if records[-1]["status"] != "MODEL_CHECKED_FINITE":
            raise SystemExit(2)
    if args.mutants or args.only:
        for name, (before, after, must_fail) in MUTATIONS.items():
            if args.only and name != args.only:
                continue
            original = baseline.decode()
            line_ending = "\r\n" if "\r\n" in original else "\n"
            before = before.replace("\n", line_ending)
            after = after.replace("\n", line_ending)
            if original.count(before) != 1:
                raise ValueError(f"Mutation does not match exactly once: {name}")
            mutant = original.replace(before, after).encode()
            records.append(execute(name, mutant, must_fail, base, sources))
            if records[-1]["status"] != "MODEL_MUTANT_KILLED":
                raise SystemExit(3)
    manifest = {"schema": "atp-v24-ra-finite-model-run-v1", "claim": "FINITE_MODEL_ONLY_NOT_SOLIDITY_OR_REFINEMENT_PROOF", "binary": {"path": str(BINARY), "sha256": PINNED_BINARY_SHA}, "runner": file_record(Path(__file__)), "runnerSnapshot": file_record(base / "runner_snapshot.py"), "canonicalModel": file_record(HERE / "atp_ra.smv"), "sourceStart": sources, "sourceEnd": source_snapshot(), "runs": records}
    (base / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("MANIFEST=" + str(base / "manifest.json"), flush=True)


if __name__ == "__main__":
    main()
