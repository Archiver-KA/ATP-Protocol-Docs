"""F24-8 exact-input compiler replay controller. --validate-only never starts WSL.

Compilation requires both --run and --confirm-serial-slot. The scheduling flag is
an operator assertion, not process detection: wait for other heavy jobs first.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import traceback

from comparison import compare_fields, compare_module, compiler_fields, json_bytes, production_fields, sha
from derive_input import derive

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CONTROL_FILES = [HERE / "candidate.json", HERE / "comparison.py", Path(__file__).resolve(), HERE / "run_linux.sh", HERE / "derive_input.py"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def relative(path):
    return path.resolve().relative_to(ROOT).as_posix()


def project_path(name):
    path = (ROOT / name).resolve()
    require(path.is_relative_to(ROOT), f"Path outside workspace: {name}")
    return path


def file_record(path):
    raw = path.read_bytes()
    return {"path": relative(path), "bytes": len(raw), "sha256": sha(raw)}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.write_bytes(json_bytes(value))


def linux_path(path):
    text = str(path.resolve())
    match = re.fullmatch(r"([A-Za-z]):[\\/](.*)", text)
    require(match is not None, "WSL mapping requires a local Windows drive path")
    return "/mnt/" + match[1].lower() + "/" + match[2].replace("\\", "/")


def validate_inputs(derived_standard_json=False):
    candidate = load_json(HERE / "candidate.json")
    limits = candidate["resourceLimits"]
    require(0 < limits["maxAddressSpaceKiB"] <= 2621440, "Compiler address-space cap exceeds 2.5 GiB")
    require(all(isinstance(limits[key], int) and limits[key] > 0 for key in limits), "Resource limits must be positive integers")
    files = {relative(path): file_record(path) for path in CONTROL_FILES}
    require(b"\r" not in (HERE / "run_linux.sh").read_bytes(), "Linux wrapper must use LF bytes")
    for item in [candidate["compiler"], *candidate["references"].values()]:
        path = project_path(item["path"])
        record = file_record(path)
        require(record["sha256"] == item["sha256"], f"Pinned input changed: {item['path']}")
        files[item["path"]] = record
    refs = {name: load_json(project_path(item["path"])) for name, item in candidate["references"].items()}
    compiler_input = refs["compilerInput"]
    build = refs["staticBuildInfo"]
    manifest = refs["verificationManifest"]
    source_map = refs["sourceAbiMap"]
    require(build["input"] == compiler_input, "Retained AST/build input differs from pinned standard JSON")
    require(compiler_input["language"] == "Solidity", "Expected Solidity standard JSON")
    settings = compiler_input["settings"]
    require(settings["optimizer"] == {"enabled": True, "runs": 500} and settings["viaIR"] is True and settings["evmVersion"] == "cancun", "Frozen compiler settings do not match candidate")
    require(not settings.get("libraries"), "Unexpected external library linking")
    require(set(compiler_input["sources"]) == set(build["output"]["sources"]), "Compiler input/output source sets differ")
    frozen_files = {item["path"]: item["sha256"] for item in manifest["files"]}
    representations = []
    for name, source in sorted(compiler_input["sources"].items()):
        require(set(source) == {"content"}, f"Source must have only literal content: {name}")
        raw = project_path(name).read_bytes()
        embedded = source["content"].encode("utf-8")
        require(embedded == raw or embedded == raw.replace(b"\r\n", b"\n"), f"Source/input content mismatch: {name}")
        require(sha(raw) == frozen_files[name], f"Source differs from candidate verification manifest: {name}")
        record = file_record(project_path(name))
        files[name] = record
        representations.append({**record, "compilerContentSha256": sha(embedded),
                                "representation": "RAW" if raw == embedded else "LF_NORMALIZED_IN_ORIGINAL_INPUT"})
    require(len(representations) == 67, "Candidate source closure must have 67 units")
    production_paths = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.sol"))
    require(production_paths == sorted(x["path"] for x in source_map["sources"]) and len(production_paths) == 34, "Production source set changed")
    modules = {x["module"]: x for x in manifest["modules"]}
    mapped_modules = {x["module"]: x for x in source_map["modules"]}
    selected = candidate["selectedModules"]
    require(len(selected) == len(set(selected)) == 16 and set(selected) == set(modules) == set(mapped_modules), "Selected module set mismatch")
    snapshot = []
    static_production = []
    for name in selected:
        item, mapped = modules[name], mapped_modules[name]
        artifact_record = item["artifact"]
        record = file_record(project_path(artifact_record["path"]))
        require(record["sha256"] == artifact_record["sha256"] == mapped["artifact"]["sha256"], f"Artifact hash/map mismatch: {name}")
        artifact = load_json(project_path(artifact_record["path"]))
        source = mapped["source"]
        require(artifact["metadata"]["settings"]["compilationTarget"] == {source: name}, f"Artifact target mismatch: {name}")
        static = build["output"]["contracts"][source][name]
        comparison = compare_fields(compiler_fields(static), production_fields(artifact))
        require(comparison["allExact"], f"Retained static and production fields differ: {name}; investigate before compiler replay")
        static_production.append({"module": name, **comparison})
        files[record["path"]] = record
        snapshot.append({"module": name, "source": source, "productionArtifactRecord": record,
                         "retainedStaticContract": {key: static[key] for key in ["evm", "metadata", "abi"]},
                         "mappedProductionArtifact": {key: artifact[key] for key in ["abi", "rawMetadata", "bytecode", "deployedBytecode", "methodIdentifiers"]}})
    active_input = candidate["references"]["compilerInput"]
    extraction = None
    if derived_standard_json:
        derived_config = candidate["derivedStandardJson"]
        for item in derived_config.values():
            record = file_record(project_path(item["path"]))
            require(record["sha256"] == item["sha256"], "Derived input/extraction pin mismatch")
            files[item["path"]] = record
        extraction = load_json(project_path(derived_config["extraction"]["path"]))
        expected_raw, closure = derive(project_path(active_input["path"]).read_bytes(), build)
        actual_raw = project_path(derived_config["payload"]["path"]).read_bytes()
        require(expected_raw == actual_raw, "Derived payload is not the documented exact extraction")
        require(extraction["original"] == active_input and extraction["derived"] == derived_config["payload"], "Extraction provenance differs from candidate pins")
        require(all(extraction[key] == value for key, value in closure.items()), "Extraction closure/retained-field evidence differs")
        for item in [extraction["extractor"], extraction["sourceBuildInfo"], *extraction["schemaAndDriverEvidence"]]:
            record = file_record(project_path(item["path"]))
            require(record["sha256"] == item["sha256"], "Extraction evidence binding changed")
            files[item["path"]] = record
        active_input = derived_config["payload"]
    return {"candidate": candidate, "files": files, "sourceRepresentations": representations,
            "activeInput": active_input, "extraction": extraction,
            "sourcePaths": production_paths, "referenceSnapshot": snapshot, "staticProductionComparison": static_production,
            "sourceIds": {name: item["id"] for name, item in build["output"]["sources"].items()},
            "compilerContractKeys": sorted(source + ":" + name for source, group in build["output"]["contracts"].items() for name in group)}


def after_bindings(context):
    after, changed = {}, []
    for name, before in context["files"].items():
        path = project_path(name)
        current = file_record(path) if path.is_file() else {"path": name, "missing": True}
        after[name] = current
        if current != before:
            changed.append(name)
    paths = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.sol"))
    if paths != context["sourcePaths"]:
        changed.append("PRODUCTION_SOURCE_PATH_SET")
    return after, changed


def integer_file(path):
    return int(path.read_text(encoding="ascii").strip()) if path.is_file() else None


def capture_files(folder):
    return [file_record(p) for p in sorted(folder.iterdir()) if p.is_file() and p.name != "result.json"]


def execute(context, folder, mode):
    candidate = context["candidate"]
    compiler = project_path(candidate["compiler"]["path"])
    compiler_input = project_path(context["activeInput"]["path"])
    captures = {"compiler.solc": compiler, "input.json": compiler_input,
                "linux-runner.sh": HERE / "run_linux.sh", "runner.py.snapshot": Path(__file__).resolve(),
                "comparison.py.snapshot": HERE / "comparison.py", "candidate.json": HERE / "candidate.json",
                "derive_input.py.snapshot": HERE / "derive_input.py"}
    if context["extraction"] is not None:
        captures["original-foundry-envelope.json"] = project_path(candidate["references"]["compilerInput"]["path"])
        captures["extraction.json"] = project_path(candidate["derivedStandardJson"]["extraction"]["path"])
    captured = {}
    for name, source in captures.items():
        raw = source.read_bytes()
        require(sha(raw) == context["files"][relative(source)]["sha256"], f"Input changed while capturing: {source}")
        (folder / name).write_bytes(raw)
        captured[name] = sha(raw)
    write_json(folder / "reference-snapshot.json", context["referenceSnapshot"])
    captured["reference-snapshot.json"] = sha((folder / "reference-snapshot.json").read_bytes())
    limits = candidate["resourceLimits"]
    wsl_exe = shutil.which("wsl.exe")
    require(wsl_exe is not None, "wsl.exe is unavailable")
    command = [wsl_exe, "--distribution", candidate["wsl"]["distribution"], "--user", candidate["wsl"]["user"], "--exec",
               "/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "LC_ALL=C", "LANG=C",
               "/usr/bin/unshare", "--user", "--map-root-user", "--net", "/bin/bash", "--noprofile", "--norc",
               linux_path(folder / "linux-runner.sh"), "preflight" if mode == "preflight" else "compile", linux_path(folder),
               candidate["compiler"]["sha256"], context["activeInput"]["sha256"], candidate["compiler"]["expectedVersionToken"],
               str(limits["maxAddressSpaceKiB"]), str(limits["hardCpuSeconds"]), str(limits["wallTimeoutSeconds"]), str(limits["timeoutKillGraceSeconds"])]
    env = {key: value for key, value in os.environ.items() if key.upper() in ["SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"]}
    record = {"command": command, "startedAtUtc": now(), "windowsEnvironmentNamesPassed": sorted(env),
              "linuxEnvironmentCleared": True, "namespace": "new user namespace mapped to calling orina user; new network namespace",
              "resourceLimits": limits, "capturedInputsSha256": captured, "pid": None, "exitCode": None}
    with (folder / "wsl.stdout").open("wb") as stdout, (folder / "wsl.stderr").open("wb") as stderr:
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr, env=env, cwd=folder)
        record["pid"] = process.pid
        write_json(folder / "execution.json", record)
        try:
            record["exitCode"] = process.wait(timeout=90 if mode == "preflight" else limits["wallTimeoutSeconds"] + limits["timeoutKillGraceSeconds"] + 90)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
            record["supervisorWaitExpired"] = isinstance(error, subprocess.TimeoutExpired)
            record["supervisorInterrupted"] = isinstance(error, KeyboardInterrupt)
            record["processStillLiveAtObservation"] = process.poll() is None
            record["limitation"] = "WSL supervisor exceeded observation deadline. Do not restart automatically; inspect this owned PID and Linux timeout/wrapper state."
            write_json(folder / "execution.json", record)
            raise RuntimeError("WSL supervisor did not complete; process state remains unproven and no canonical result is written") from error
    record["finishedAtUtc"] = now()
    record["compilerExitCode"] = integer_file(folder / "compiler.exit-code.txt")
    record["timeoutWrapperExitCode"] = integer_file(folder / "timeout.exit-code.txt")
    record["compilerVersionExitCode"] = integer_file(folder / "compiler-version.exit-code.txt")
    record["capturedInputChanges"] = [name for name, digest in captured.items() if not (folder / name).is_file() or sha((folder / name).read_bytes()) != digest]
    write_json(folder / "execution.json", record)
    require(not record["capturedInputChanges"], "Captured executable/input/controller changed during execution")
    return record


def compare_output(context, folder):
    raw = (folder / "compiler-output.json.raw").read_bytes()
    # No prefix stripping, console-message filtering or metadata repair.
    output = json.loads(raw.decode("utf-8"))
    require(isinstance(output, dict), "Compiler output is not a JSON object")
    errors = output.get("errors", [])
    compiler_errors = [item for item in errors if item.get("severity") == "error"]
    contracts = output.get("contracts", {})
    keys = sorted(source + ":" + name for source, group in contracts.items() for name in group)
    ids = {name: item.get("id") for name, item in output.get("sources", {}).items()}
    modules = []
    for reference in context["referenceSnapshot"]:
        name, source = reference["module"], reference["source"]
        row = {"module": name, "source": source}
        try:
            row.update(compare_module(contracts[source][name], reference["retainedStaticContract"], reference["mappedProductionArtifact"]))
        except (KeyError, ValueError, TypeError) as error:
            row.update(allExact=False, comparisonError=repr(error))
        modules.append(row)
    result = {"rawCompilerOutput": file_record(folder / "compiler-output.json.raw"), "compilerDiagnostics": errors,
              "compilerErrors": compiler_errors, "sourceIdsMatch": ids == context["sourceIds"],
              "completeCompilerContractKeySetMatches": keys == context["compilerContractKeys"], "modules": modules}
    result["allExact"] = not compiler_errors and result["sourceIdsMatch"] and result["completeCompilerContractKeySetMatches"] and all(x["allExact"] for x in modules)
    write_json(folder / "comparison.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--validate-only", action="store_true", help="Read/hash/compare retained files only; never invokes WSL or solc")
    mode.add_argument("--preflight", action="store_true", help="Check WSL namespace/limits and solc --version; no compilation")
    mode.add_argument("--run", action="store_true", help="Compile exactly once; requires explicitly scheduled serial slot")
    parser.add_argument("--confirm-serial-slot", action="store_true", help="Assert other heavy compiler/prover jobs have finished; does not detect them")
    parser.add_argument("--derived-standard-json", action="store_true", help="Use pinned, documented SolcInput extraction instead of the original Foundry envelope")
    args = parser.parse_args()
    if args.run and not args.confirm_serial_slot:
        parser.error("--run requires --confirm-serial-slot after the root schedules an exclusive heavy-job slot")
    mode_name = "validate-only" if args.validate_only else "preflight" if args.preflight else "compile"
    folder = HERE / ("runs" if args.run else "preflight" if args.preflight else "validation") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True, exist_ok=False)
    report = {"schema": "atp-v24-exact-compiler-replay-v2", "mode": mode_name, "startedAtUtc": now(),
              "inputKind": "DERIVED_STANDARD_JSON_FROM_FOUNDRY_ENVELOPE" if args.derived_standard_json else "RAW_FOUNDRY_ENVELOPE",
              "pythonVersion": platform.python_version(), "status": "INCOMPLETE", "scope": "Exact candidate compiler replay; not compiler correctness, constructor execution or deployed-runtime proof",
              "compilationStarted": False, "limitations": [
                  "Per-process RLIMIT_AS caps compiler virtual address space at 2.5 GiB; this is not a WSL-wide cgroup or aggregate-RSS limit.",
                  "Exact bytecode comparison includes the entire CBOR trailer and immutable placeholder bytes; nothing is normalized away.",
                  "Only an optional 0x bytecode transport prefix is decoded. JSON objects compare by keys/values; no missing/empty ABI field reconciliation occurs.",
                  "The scheduler flag is explicit caller intent, not an automatic check that unrelated jobs are stopped.",
                  "Successful replay does not establish constructor arguments, immutable deployment substitution, deployed addresses, onchain bytecode or G7."]}
    context = None
    try:
        context = validate_inputs(args.derived_standard_json)
        write_json(folder / "bindings-before.json", context["files"])
        write_json(folder / "sources-before.json", context["sourceRepresentations"])
        write_json(folder / "retained-static-production-comparison.json", context["staticProductionComparison"])
        report["selectedModules"] = context["candidate"]["selectedModules"]
        report["sourceCount"] = len(context["sourceRepresentations"])
        report["activeCompilerInput"] = context["activeInput"]
        report["extraction"] = context["candidate"]["derivedStandardJson"]["extraction"] if args.derived_standard_json else None
        if mode_name == "validate-only":
            report["status"] = "INPUTS_VALIDATED_NO_WSL_NO_COMPILATION"
        else:
            execution = execute(context, folder, mode_name)
            report["execution"] = execution
            report["compilationStarted"] = (folder / "compiler-output.json.raw").exists()
            require(execution["exitCode"] == 0, "WSL/namespace/compiler/timeout execution failed; raw output and status files are preserved")
            require(execution["compilerVersionExitCode"] == 0, "Compiler version preflight did not complete")
            if mode_name == "preflight":
                report["status"] = "PREFLIGHT_PASS_NO_COMPILATION"
            else:
                require(execution["compilerExitCode"] == execution["timeoutWrapperExitCode"] == 0, "Compiler did not exit normally with status zero")
                comparison = compare_output(context, folder)
                report["comparisonAllExact"] = comparison["allExact"]
                require(comparison["allExact"], "Compiler outputs differ from retained references or include compiler errors")
                report["status"] = "DERIVED_INPUT_EXACT_ARTIFACT_MATCH_NOT_DEPLOYMENT_PROOF" if args.derived_standard_json else "EXACT_REPLAY_MATCH_NOT_DEPLOYMENT_PROOF"
    except (Exception, KeyboardInterrupt) as error:
        report["status"] = "FAILED_OR_INCOMPLETE"
        report["error"] = repr(error)
        (folder / "controller-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        report["compilationStarted"] = (folder / "compiler-output.json.raw").exists()
        if context is not None:
            try:
                after, changed = after_bindings(context)
                write_json(folder / "bindings-after.json", after)
                write_json(folder / "sources-after.json", [after[item["path"]] for item in context["sourceRepresentations"]])
                report["inputChangesDuringRun"] = changed
                if changed:
                    report["status"] = "FAILED_OR_INCOMPLETE"
                    report["bindingError"] = "One or more candidate source/reference/controller inputs changed"
            except Exception as error:
                report["status"] = "FAILED_OR_INCOMPLETE"
                report["bindingError"] = repr(error)
        report["finishedAtUtc"] = now()
        report["capturedFiles"] = capture_files(folder)
        write_json(folder / "result.json", report)
    if report["status"] in ["EXACT_REPLAY_MATCH_NOT_DEPLOYMENT_PROOF", "DERIVED_INPUT_EXACT_ARTIFACT_MATCH_NOT_DEPLOYMENT_PROOF"]:
        write_json(HERE / "canonical.json", {"result": (folder / "result.json").relative_to(HERE).as_posix(),
                   "resultSha256": sha((folder / "result.json").read_bytes()), "status": report["status"]})
    print(json.dumps({"status": report["status"], "mode": mode_name, "compilationStarted": report["compilationStarted"], "evidence": relative(folder / "result.json"), "error": report.get("error")}, indent=2), flush=True)
    return 1 if report["status"] == "FAILED_OR_INCOMPLETE" else 0


if __name__ == "__main__":
    raise SystemExit(main())
