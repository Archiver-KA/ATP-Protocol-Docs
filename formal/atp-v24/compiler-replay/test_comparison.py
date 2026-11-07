"""Pure comparison tests; no WSL, compiler, network or protocol execution."""
import copy
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import unittest

import comparison

HERE = Path(__file__).resolve().parent


def fixture():
    trailer = bytes.fromhex("a164736f6c6343000818")
    object_hex = (b"\x60\x00\xf3" + trailer + len(trailer).to_bytes(2, "big")).hex()
    bytecode = {"object": object_hex, "sourceMap": "0:1:0", "linkReferences": {}}
    runtime = {**bytecode, "immutableReferences": {"12": [{"start": 0, "length": 1}]}}
    abi = [{"type": "function", "name": "f", "stateMutability": "view", "inputs": [
        {"type": "tuple", "name": "p", "components": [{"type": "uint256", "name": "n"}, {"type": "address", "name": "a"}]}], "outputs": []}]
    static = {"abi": abi, "metadata": '{"compiler":{"version":"0.8.24+commit.e11b9ed9"}}',
              "evm": {"bytecode": bytecode, "deployedBytecode": runtime, "methodIdentifiers": {"f((uint256,address))": "00000001"}}}
    production = {"abi": copy.deepcopy(abi), "rawMetadata": static["metadata"],
                  "bytecode": {**copy.deepcopy(bytecode), "object": "0x" + object_hex},
                  "deployedBytecode": {**copy.deepcopy(runtime), "object": "0x" + object_hex},
                  "methodIdentifiers": copy.deepcopy(static["evm"]["methodIdentifiers"])}
    return static, production


class StrictComparison(unittest.TestCase):
    def test_exact_fixture_and_transport_prefix_match(self):
        static, production = fixture()
        self.assertTrue(comparison.compare_module(copy.deepcopy(static), static, production)["allExact"])

    def test_cbor_only_byte_change_is_not_normalized(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        raw = bytearray.fromhex(actual["evm"]["deployedBytecode"]["object"])
        raw[-3] ^= 1
        actual["evm"]["deployedBytecode"]["object"] = raw.hex()
        result = comparison.compare_module(actual, static, production)
        self.assertFalse(result["allExact"])
        self.assertFalse(result["retainedStatic"]["fields"]["runtime"]["equal"])

    def test_creation_byte_change_is_not_normalized(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        actual["evm"]["bytecode"]["object"] = "61" + actual["evm"]["bytecode"]["object"][2:]
        self.assertFalse(comparison.compare_module(actual, static, production)["allExact"])

    def test_metadata_whitespace_change_fails_exact_string_comparison(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        actual["metadata"] = actual["metadata"].replace('{"compiler"', '{ "compiler"')
        self.assertFalse(comparison.compare_module(actual, static, production)["allExact"])

    def test_tuple_component_change_fails(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        actual["abi"][0]["inputs"][0]["components"][0]["type"] = "uint128"
        self.assertFalse(comparison.compare_module(actual, static, production)["allExact"])

    def test_missing_empty_abi_outputs_is_a_difference(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        del actual["abi"][0]["outputs"]
        self.assertFalse(comparison.compare_module(actual, static, production)["allExact"])

    def test_immutable_reference_offset_change_fails(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        actual["evm"]["deployedBytecode"]["immutableReferences"]["12"][0]["start"] = 1
        self.assertFalse(comparison.compare_module(actual, static, production)["allExact"])

    def test_absent_immutable_references_not_equated_with_empty_map(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        del actual["evm"]["deployedBytecode"]["immutableReferences"]
        static["evm"]["deployedBytecode"]["immutableReferences"] = {}
        self.assertFalse(comparison.compare_module(actual, static, production)["allExact"])

    def test_absent_immutable_references_match_only_absent(self):
        static, production = fixture()
        del static["evm"]["deployedBytecode"]["immutableReferences"]
        del production["deployedBytecode"]["immutableReferences"]
        self.assertTrue(comparison.compare_module(copy.deepcopy(static), static, production)["allExact"])

    def test_library_link_reference_difference_fails(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        actual["evm"]["bytecode"]["linkReferences"] = {"lib.sol": {"Lib": [{"start": 0, "length": 20}]}}
        self.assertFalse(comparison.compare_module(actual, static, production)["allExact"])

    def test_source_map_difference_fails(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        actual["evm"]["bytecode"]["sourceMap"] = "0:2:0"
        self.assertFalse(comparison.compare_module(actual, static, production)["allExact"])

    def test_selector_difference_fails(self):
        static, production = fixture()
        actual = copy.deepcopy(static)
        actual["evm"]["methodIdentifiers"]["f((uint256,address))"] = "00000002"
        self.assertFalse(comparison.compare_module(actual, static, production)["allExact"])

    def test_unresolved_placeholder_rejected(self):
        with self.assertRaises(ValueError):
            comparison.object_bytes("__$1234567890123456789012345678901234$__")

    def test_odd_length_and_non_hex_rejected(self):
        for value in ["0x123", "not-hex", 15]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                comparison.object_bytes(value)


if __name__ == "__main__":
    started = datetime.now(timezone.utc).isoformat()
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(StrictComparison))
    log = stream.getvalue()
    print(log)
    folder = HERE / "comparison-tests" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "tests.log").write_text(log, encoding="utf-8")
    record = {"startedAtUtc": started, "finishedAtUtc": datetime.now(timezone.utc).isoformat(),
              "scope": "Synthetic pure comparison helper tests; no compiler, WSL, network or protocol execution",
              "testsRun": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "passed": result.wasSuccessful(),
              "testSha256": comparison.sha(Path(__file__).read_bytes()), "comparisonSha256": comparison.sha((HERE / "comparison.py").read_bytes()),
              "logSha256": comparison.sha((folder / "tests.log").read_bytes())}
    (folder / "result.json").write_bytes(comparison.json_bytes(record))
    raise SystemExit(0 if result.wasSuccessful() else 1)
