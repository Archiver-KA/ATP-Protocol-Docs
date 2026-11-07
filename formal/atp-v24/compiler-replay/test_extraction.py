"""Small negative controls for the envelope extractor; no compiler/network calls."""
import copy
import json
from pathlib import Path
import unittest
from derive_input import HERE, ROOT, derive, top_lexemes


class ExtractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        candidate = json.loads((HERE / "candidate.json").read_text())
        cls.raw = (ROOT / candidate["references"]["compilerInput"]["path"]).read_bytes()
        cls.build = json.loads((ROOT / candidate["references"]["staticBuildInfo"]["path"]).read_bytes())

    def test_retained_raw_values_exact(self):
        payload, details = derive(self.raw, self.build)
        self.assertEqual(details["sourceCount"], 67)
        self.assertEqual(details["importCount"], 167)
        original, a = top_lexemes(self.raw)
        derived, b = top_lexemes(payload)
        self.assertEqual(set(derived), {"language", "sources", "settings"})
        for key in derived:
            self.assertEqual(a[key]["value"], b[key]["value"])
            self.assertEqual(original[key], derived[key])

    def test_duplicate_root_key_rejected(self):
        with self.assertRaises(ValueError):
            top_lexemes(b'{"language":"Solidity","language":"Yul"}')

    def test_duplicate_nested_key_rejected(self):
        with self.assertRaises(ValueError):
            top_lexemes(b'{"settings":{"viaIR":true,"viaIR":false}}')

    def test_unexpected_driver_field_rejected(self):
        obj = json.loads(self.raw)
        obj["extraArgs"] = ["--different"]
        with self.assertRaises(ValueError):
            derive(json.dumps(obj).encode(), self.build)

    def test_changed_driver_value_rejected(self):
        obj = json.loads(self.raw)
        obj["version"] = "0.8.25"
        with self.assertRaises(ValueError):
            derive(json.dumps(obj).encode(), self.build)

    def test_unembedded_import_rejected(self):
        build = copy.deepcopy(self.build)
        for source in build["output"]["sources"].values():
            nodes = source["ast"]["nodes"]
            imported = next((x for x in nodes if x.get("nodeType") == "ImportDirective"), None)
            if imported:
                imported["absolutePath"] = "missing.sol"
                break
        with self.assertRaises(ValueError):
            derive(self.raw, build)


if __name__ == "__main__":
    unittest.main(verbosity=2)
