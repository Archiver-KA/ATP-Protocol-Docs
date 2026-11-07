"""Checker rejection tests. Mutations are in memory; source/artifacts stay intact."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import unittest
from unittest.mock import patch

import build_source_map as subject
import eth_hash
import Crypto


class MappingChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.artifact = subject.read_json("out/AtomCore.sol/AtomCore.json")
        build = subject.read_json(subject.BUILD_INFO)
        cls.compiled = build["output"]["contracts"]["src/core/AtomCore.sol"]["AtomCore"]
        cls.saved = subject.read_json("formal/atp-v24/source-map/source-abi-map.json")

    def test_ethereum_keccak_not_sha3(self):
        self.assertEqual(subject.keccak(b"").hex(), "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
        self.assertEqual(subject.selector("transfer(address,uint256)"), "a9059cbb")

    def test_nested_tuple_arrays_have_canonical_selector(self):
        entry = {"type": "function", "name": "foo", "inputs": [
            {"type": "tuple[]", "components": [{"type": "uint256"}, {"type": "tuple[]", "components": [{"type": "address"}, {"type": "bytes"}]}]},
            {"type": "bytes32[2]"}]}
        self.assertEqual(subject.signature(entry), "foo((uint256,(address,bytes)[])[],bytes32[2])")
        # Independently observed with Foundry cast sig on 18 September 2026.
        self.assertEqual(subject.selector(subject.signature(entry)), "b0f0b502")

    def test_tuple_without_components_rejected(self):
        with self.assertRaisesRegex(ValueError, "Tuple ABI lacks components"):
            subject.canonical_type({"type": "tuple[]"})

    def test_wrong_recorded_selector_rejected(self):
        artifact = copy.deepcopy(self.artifact)
        artifact["methodIdentifiers"]["openDispute(bytes32)"] = "00000000"
        with self.assertRaisesRegex(ValueError, "ABI/method identifier mismatch"):
            subject.check_artifact(artifact, self.compiled, "AtomCore")

    def test_unrecorded_input_tuple_component_change_rejected(self):
        artifact, compiled = copy.deepcopy(self.artifact), copy.deepcopy(self.compiled)
        entry = next(e for e in artifact["abi"] if e.get("name") == "finalizeDisputeByAward")
        entry["inputs"][1]["components"][1]["type"] = "uint32"
        compiled["abi"] = copy.deepcopy(artifact["abi"])
        with self.assertRaisesRegex(ValueError, "ABI/method identifier mismatch"):
            subject.check_artifact(artifact, compiled, "AtomCore")

    def test_missing_entrypoint_rejected(self):
        artifact, compiled = copy.deepcopy(self.artifact), copy.deepcopy(self.compiled)
        artifact["abi"] = [e for e in artifact["abi"] if e.get("name") != "finalizeDisputeByAward"]
        compiled["abi"] = copy.deepcopy(artifact["abi"])
        with self.assertRaisesRegex(ValueError, "ABI/method identifier mismatch"):
            subject.check_artifact(artifact, compiled, "AtomCore")

    def test_unrecorded_output_component_change_rejected(self):
        artifact = copy.deepcopy(self.artifact)
        entry = next(e for e in artifact["abi"] if e.get("name") == "receiptData")
        entry["outputs"][0]["components"][0]["type"] = "uint32"
        with self.assertRaisesRegex(ValueError, "Static/production ABI mismatch"):
            subject.check_artifact(artifact, self.compiled, "AtomCore")

    def test_swapped_module_artifact_rejected(self):
        other = subject.read_json("out/ArbitrationAwardAuthority.sol/ArbitrationAwardAuthority.json")
        with self.assertRaisesRegex(ValueError, "Static/production ABI mismatch"):
            subject.check_artifact(other, self.compiled, "AtomCore")

    def test_changed_source_hash_rejected_before_map(self):
        original_record = subject.record

        def mutated_record(path):
            item = original_record(path)
            if path == "src/core/AtomCore.sol":
                item["sha256"] = "0" * 64
            return item

        with patch.object(subject, "record", side_effect=mutated_record):
            with self.assertRaisesRegex(ValueError, "Frozen input missing/changed: src/core/AtomCore.sol"):
                subject.load_inputs()

    def test_changed_artifact_hash_rejected_before_map(self):
        original_record = subject.record

        def mutated_record(path):
            item = original_record(path)
            if path == "out/AtomCore.sol/AtomCore.json":
                item["sha256"] = "0" * 64
            return item

        with patch.object(subject, "record", side_effect=mutated_record):
            with self.assertRaisesRegex(ValueError, "Frozen input missing/changed: out/AtomCore.sol/AtomCore.json"):
                subject.load_inputs()

    def test_missing_source_from_inventory_rejected(self):
        original_read = subject.read_json

        def mutated_read(path):
            obj = original_read(path)
            if path == subject.INVENTORY:
                obj["currentProductionSources"].pop()
            return obj

        with patch.object(subject, "read_json", side_effect=mutated_read):
            with self.assertRaisesRegex(ValueError, "34-source candidate"):
                subject.load_inputs()

    def test_missing_selected_module_rejected(self):
        original_read = subject.read_json

        def mutated_read(path):
            obj = original_read(path)
            if path == subject.MANIFEST:
                obj["modules"].pop()
            return obj

        with patch.object(subject, "read_json", side_effect=mutated_read):
            with self.assertRaisesRegex(ValueError, "Deployment module selection mismatch"):
                subject.load_inputs()

    def test_swapped_normative_enum_ordinals_rejected(self):
        original_read = subject.read_json

        def mutated_read(path):
            obj = original_read(path)
            if path == subject.BUILD_INFO:
                nodes = subject.walk(obj["output"]["sources"]["src/interfaces/IAtomCore.sol"]["ast"])
                enum = next(n for n in nodes if n["nodeType"] == "EnumDefinition" and n["name"] == "FinalizationRoute")
                enum["members"][8], enum["members"][9] = enum["members"][9], enum["members"][8]
            return obj

        with patch.object(subject, "read_json", side_effect=mutated_read):
            with self.assertRaisesRegex(ValueError, "Normative enum order mismatch"):
                subject.build_map()

    def test_changed_committee_typehash_preimage_rejected(self):
        original_read = subject.read_json

        def mutated_read(path):
            obj = original_read(path)
            if path == subject.BUILD_INFO:
                nodes = subject.walk(obj["output"]["sources"]["src/resolution/ArbitrationAwardAuthority.sol"]["ast"])
                constant = next(n for n in nodes if n["nodeType"] == "VariableDeclaration" and n["name"] == "COMMITTEE_TYPEHASH")
                constant["value"]["arguments"][0]["value"] = "WrongCommittee(address onlyMember)"
            return obj

        with patch.object(subject, "read_json", side_effect=mutated_read):
            with self.assertRaisesRegex(ValueError, "Typehash preimage absent from normative spec"):
                subject.build_map()

    def test_inherited_and_overloaded_mutators_are_present(self):
        rows = self.saved["entrypoints"]
        transfers = [r for r in rows if r["module"] == "ATPReceipt" and r["signature"].startswith("safeTransferFrom(")]
        self.assertEqual(len(transfers), 2)
        self.assertNotEqual(transfers[0]["selector"], transfers[1]["selector"])
        role = next(r for r in rows if r["module"] == "EscrowVault" and r["signature"] == "grantRole(bytes32,address)")
        self.assertTrue(role["inheritedImplementation"])
        self.assertEqual(role["implementation"]["path"], "lib/openzeppelin-contracts/contracts/access/AccessControl.sol")

    def test_all_read_abis_are_included_without_proof_promotion(self):
        rows = self.saved["entrypoints"]
        self.assertEqual(len(rows), 298)
        self.assertEqual(sum(r["classification"] == "MUTATOR" for r in rows), 79)
        self.assertTrue(all(r["formalCoverage"]["implementationRefinement"] == "NOT_PROVED_BY_THIS_MAP" for r in rows))
        self.assertEqual({r["v24ProofStatus"] for r in self.saved["historicalClaimDispositions"]}, {"OPEN_NO_HISTORICAL_RESULT_TRANSFER"})


if __name__ == "__main__":
    started = datetime.now(timezone.utc).isoformat()
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(MappingChecks)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    log = stream.getvalue()
    print(log)
    folder = Path(__file__).resolve().parent
    log_path = folder / "checker-tests.log"
    log_path.write_text(log, encoding="utf-8", newline="\n")
    report = {"schema": "atp-v24-source-map-checker-tests-v1", "claim": "CHECKER_REJECTION_TESTS_NOT_PROTOCOL_PROOF",
              "startedAtUtc": started, "finishedAtUtc": datetime.now(timezone.utc).isoformat(),
              "testsRun": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
              "passed": result.wasSuccessful(), "mutationScope": "In-memory parsed input objects or mocked read values; production files and historical evidence untouched.",
              "toolchain": {"python": sys.version, "executable": sys.executable, "platform": platform.platform(), "eth_hash": eth_hash.__version__, "pycryptodome": Crypto.__version__},
              "bindings": [{"path": p.relative_to(subject.ROOT).as_posix(), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in [
                  Path(__file__).resolve(), folder / "build_source_map.py", folder / "mapping_policy.py", folder / "baseline.json", folder / "source-abi-map.json", log_path]]}
    (folder / "checker-tests.json").write_bytes(subject.encoded(report))
    raise SystemExit(0 if result.wasSuccessful() else 1)
