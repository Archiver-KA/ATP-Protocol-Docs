"""Verify and bind the finite-model evidence. This is not a proof checker for Solidity."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

ANCHORS = {
    "core_open": ("src/core/AtomCore.sol", "function openDispute("),
    "core_consensus": ("src/core/AtomCore.sol", "function finalizeDisputeByConsensus("),
    "core_award": ("src/core/AtomCore.sol", "function finalizeDisputeByAward("),
    "core_timeout": ("src/core/AtomCore.sol", "function executeTimeout("),
    "core_finalize": ("src/core/AtomCore.sol", "function _finalize("),
    "core_route": ("src/core/AtomCore.sol", "function _finalizationRoute("),
    "case_open": ("src/resolution/ArbitrationCaseManager.sol", "function openCase("),
    "case_advance": ("src/resolution/ArbitrationCaseManager.sol", "function advanceCase("),
    "case_advance_trace": ("src/resolution/ArbitrationCaseManager.sol", "function _advanceToArbitration("),
    "case_filing": ("src/resolution/ArbitrationCaseManager.sol", "function submitFilingNotice("),
    "case_attest": ("src/resolution/ArbitrationCaseManager.sol", "function attestFiling("),
    "case_consensus": ("src/resolution/ArbitrationCaseManager.sol", "function consumeConsensusDecision("),
    "case_award": ("src/resolution/ArbitrationCaseManager.sol", "function consumeAwardDecision("),
    "case_signatures": ("src/resolution/ArbitrationCaseManager.sol", "function _validateSignatures("),
    "case_coalition": ("src/resolution/ArbitrationCaseManager.sol", "function _requiredSigners("),
    "case_shape": ("src/resolution/ArbitrationCaseManager.sol", "function _validateDecisionShape("),
    "case_trace": ("src/resolution/ArbitrationCaseManager.sol", "function _appendTrace("),
    "case_digest": ("src/resolution/ArbitrationCaseManager.sol", "function _awardDigest("),
    "consensus_digest": ("src/resolution/ArbitrationCaseManager.sol", "function _consensusDigest("),
    "quorum": ("src/resolution/ArbitrationAwardAuthority.sol", "function isValidSignature("),
    "fee": ("src/settlement/SettlementEngine.sol", "function settle("),
    "window": ("src/libraries/ATPConstants.sol", "uint64 internal constant FILING_WINDOW = 14 days;"),
}

GROUPS = [
    (["P_OPEN_AUTH_TIME", "P_DISABLED_HAS_NO_CASE", "W_OPEN_BUYER", "W_OPEN_SELLER"], ["core_open", "case_open"]),
    (["W_DISABLED_TIMEOUT"], ["core_open", "core_timeout", "core_finalize"]),
    (["P_CORE_CASE_PAIR", "P_CONSUMED_IS_TERMINAL", "P_FINALITY_AT_MOST_ONCE", "P_TERMINAL_IMMUTABLE", "P_FINAL_ACCOUNTING", "P_LIVE_HAS_NO_ECONOMICS", "P_REVERT_STORAGE_STUTTER", "P_RETRY_AFTER_SETTLEMENT_FAILURE", "W_SETTLEMENT_FAILURE", "W_AWARD_WINS_THEN_BS_REJECTED", "W_BS_WINS_THEN_AWARD_REJECTED"], ["core_consensus", "core_award", "core_finalize", "case_consensus", "case_award"]),
    (["P_MIXED_TIMESTAMP_CUTOFF", "W_MIX_BUYER_TN_MINUS", "W_MIX_SELLER_TN_MINUS", "W_MIX_REJECTED_TN_STALE", "W_MIX_REJECTED_TN_PLUS"], ["case_consensus"]),
    (["P_AWARD_TIMESTAMP_CUTOFF", "W_AWARD_REJECTED_TF_MINUS", "W_AWARD_TF_ARBITRATION", "W_AWARD_TF_PLUS_RELAYER"], ["case_open", "case_award", "window"]),
    (["P_AWARD_EXACT_QUORUM", "W_QUORUM_12", "W_QUORUM_13", "W_QUORUM_23"], ["quorum", "case_award"]),
    (["P_CONSENSUS_EXACT_PAIR", "P_CONSENSUS_BOTH_SIGNATURES"], ["case_signatures", "case_coalition", "case_consensus"]),
    (["P_EXACT_CALLERS", "W_DIRECT_CONSUME_REJECTED"], ["core_consensus", "core_award", "case_consensus", "case_award"]),
    (["P_EXPIRY_STRICT", "W_EXPIRY_EXACT_REJECTED", "W_EXPIRY_PAST_REJECTED"], ["case_consensus", "case_award"]),
    (["P_PACKAGE_REQUIRED"], ["case_consensus", "case_award", "case_shape", "case_digest", "consensus_digest"]),
    (["P_TIMEOUT_NO_DISPUTE_PAYOUT", "P_ADVANCE_AVAILABLE_FROM_TN", "W_ADVANCE_TN"], ["core_timeout", "case_advance", "case_advance_trace"]),
    (["P_PROCEDURE_NO_ECONOMICS", "P_ATTEST_REQUIRES_FILING", "W_FILING_AND_ATTESTATION"], ["case_advance", "case_filing", "case_attest"]),
    (["P_FEE_ROUTE"], ["core_consensus", "core_award", "core_route", "fee"]),
    (["P_SOURCE_ROUTE"], ["core_route", "core_award", "case_consensus", "case_award"]),
    (["P_TRACE_BOUND", "P_AWARD_AUTO_ADVANCE_TRACE"], ["case_open", "case_filing", "case_attest", "case_advance_trace", "case_consensus", "case_award", "case_trace"]),
    (["P_BS_REMAINS_AVAILABLE", "W_BS_NEGOTIATION", "W_BS_ARBITRATION", "W_BS_BEATS_OFFCHAIN_AWARD"], ["core_consensus", "case_consensus", "case_award"]),
    (["P_AWARD_AVAILABLE_FROM_TF", "W_AWARD_TF_STALE_NO_FILING", "W_AWARD_RELEASE", "W_AWARD_REFUND", "W_AWARD_SPLIT"], ["core_award", "case_award", "case_shape", "quorum"]),
    (["W_FINAL_STAGE_CAN_STALL"], ["core_timeout", "case_advance", "case_consensus", "case_award"]),
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_file(record: dict) -> None:
    path = ROOT / record["path"]
    assert path.is_file(), f"Missing artifact: {path}"
    assert sha(path) == record["sha256"], f"Hash mismatch: {path}"
    if "bytes" in record:
        assert path.stat().st_size == record["bytes"], f"Length mismatch: {path}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    manifest_path = args.manifest.resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["claim"] == "FINITE_MODEL_ONLY_NOT_SOLIDITY_OR_REFINEMENT_PROOF"
    for key in ("runner", "runnerSnapshot", "canonicalModel"):
        verify_file(manifest[key])
    assert manifest["sourceStart"] == manifest["sourceEnd"]
    for relative, digest in manifest["sourceStart"].items():
        assert sha(ROOT / relative) == digest, f"Source changed: {relative}"
    spec = importlib.util.spec_from_file_location("run_model", HERE / "run_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    canonical = (HERE / "atp_ra.smv").read_bytes()
    properties = dict(re.findall(r"^CTLSPEC NAME ([A-Z0-9_]+) := (.+)$", canonical.decode(), re.M))
    rows = {row["label"]: row for row in manifest["runs"]}
    assert len(rows) == 1 + len(module.MUTATIONS) == len(manifest["runs"])
    assert set(rows) == {"baseline", *module.MUTATIONS}
    source_map = {}
    for names, anchors in GROUPS:
        for name in names:
            assert name not in source_map, f"Duplicate map: {name}"
            source_map[name] = anchors
    assert set(source_map) == set(properties), f"Unmapped/extraneous properties: {set(source_map) ^ set(properties)}"
    for name, row in rows.items():
        assert row["exitCode"] == 0 and row["verdictsCompleteAndUniquelyNamed"]
        assert row["transitionRelationTotal"] and row["sourceSnapshotUnchanged"] and not row["toolErrors"]
        assert row["runnerSnapshotSha256"] == manifest["runnerSnapshot"]["sha256"]
        assert set(row["results"]) == set(properties)
        folder = manifest_path.parent / name
        assert json.loads((folder / "result.json").read_text()) == row
        for record in row["files"]:
            verify_file(record)
        for record in row["propertyRecords"]:
            verify_file(record["file"])
            assert record["formula"].strip() == properties[record["name"]].strip()
            assert record["verdictCount"] == 1
            content = (ROOT / record["file"]["path"]).read_text()
            observed = re.findall(r"^-- specification (.*?)\s+is (true|false)\s*$", content, re.M)
            assert len(observed) == 1 and (observed[0][1] == "true") == row["results"][record["name"]]
        expected_model = canonical
        if name == "baseline":
            assert row["status"] == "MODEL_CHECKED_FINITE" and all(row["results"].values())
        else:
            before, after, false_names = module.MUTATIONS[name]
            original = canonical.decode()
            line_ending = "\r\n" if "\r\n" in original else "\n"
            before, after = before.replace("\n", line_ending), after.replace("\n", line_ending)
            assert original.count(before) == 1
            expected_model = original.replace(before, after).encode()
            assert row["status"] == "MODEL_MUTANT_KILLED" and row["expectedFalseProperties"] == false_names
            for false_name in false_names:
                assert row["results"][false_name] is False
                trace = (folder / "checks" / (false_name + ".txt")).read_text()
                assert "Trace Type: Counterexample" in trace
        assert (folder / "input.smv").read_bytes() == expected_model, f"Unexpected model mutation: {name}"
    anchors = {}
    for name, (relative, needle) in ANCHORS.items():
        text = (ROOT / relative).read_text(encoding="utf-8")
        assert text.count(needle) == 1, f"Ambiguous source anchor: {name}"
        anchors[name] = {"path": relative, "declaration": needle, "line": text[:text.index(needle)].count("\n") + 1, "sourceSha256": sha(ROOT / relative)}
    report = {
        "schema": "atp-v24-ra-finite-model-binding-v1",
        "createdAtUtc": datetime.now(timezone.utc).isoformat(),
        "status": "MODEL_CHECKED_FINITE_AND_MODEL_MUTATION_TESTED",
        "implementationRefinementStatus": "NOT_PROVED",
        "sourceMappingStatus": "MANUAL_MODEL_TO_DECLARATION_TRACEABILITY_ONLY",
        "manifest": {"path": manifest_path.relative_to(ROOT).as_posix(), "sha256": sha(manifest_path)},
        "verifierSha256": sha(Path(__file__)),
        "documentation": {"path": (HERE / "README.md").relative_to(ROOT).as_posix(), "sha256": sha(HERE / "README.md")},
        "modelSha256": sha(HERE / "atp_ra.smv"),
        "productionSourceCount": len(manifest["sourceStart"]),
        "propertyCount": len(properties),
        "safetyAndAvailabilityProperties": sum(name.startswith("P_") for name in properties),
        "witnessProperties": sum(name.startswith("W_") for name in properties),
        "mutantCount": len(module.MUTATIONS),
        "baselineReachability": rows["baseline"]["reachableStateOutput"],
        "allExecutedVerdicts": sum(len(row["results"]) for row in rows.values()),
        "anchors": anchors,
        "properties": [{"name": name, "formula": formula.strip(), "anchors": source_map[name], "baselineResult": True} for name, formula in properties.items()],
        "mutations": [{"name": name, "expectedFalse": row["expectedFalseProperties"], "observedFalse": row["falseProperties"], "status": row["status"]} for name, row in rows.items() if name != "baseline"],
    }
    destination = HERE / "evidence-binding.json"
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "implementationRefinementStatus", "productionSourceCount", "propertyCount", "safetyAndAvailabilityProperties", "witnessProperties", "mutantCount", "baselineReachability", "allExecutedVerdicts")}, indent=2))


if __name__ == "__main__":
    main()
