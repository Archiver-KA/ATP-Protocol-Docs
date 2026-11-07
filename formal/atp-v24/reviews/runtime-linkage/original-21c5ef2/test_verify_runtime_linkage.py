"""Pure/fake-RPC runtime linkage checks. No compiler, EVM, signer, real RPC or broadcast."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("atp_runtime_verifier_tests", HERE / "verify_runtime_linkage.py")
r = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(r)
OWNER = "0x" + "11" * 20
BROADCASTER = "0x" + "22" * 20
DECLARATION = r.HELPER_SOURCE + ":BscTestnetAuthorityWallet.owner"


def fixture():
    template = b"\x60" + bytes(32) + b"\x00" + b"\xa0" + b"\x00\x01"
    refs = {"17": [{"start": 1, "length": 32}]}
    declarations = {"17": {"qualifiedName": DECLARATION, "type": "address"}}
    return template, refs, declarations, {DECLARATION: OWNER}


def helpers():
    return {"schemaVersion": 1, "protocolVersion": "2.4.0", "chainId": 97,
            "deploymentFromBlock": 100, "deploymentToBlock": 120, "owner": OWNER,
            "broadcaster": BROADCASTER,
            "wallets": {name: "0x" + f"{i:040x}" for i, name in enumerate(r.HELPER_ROLES, 100)}}


class FakeRpc:
    def __init__(self, code, wrong_chain=False, reorg=False):
        self.code, self.wrong_chain, self.reorg = code, wrong_chain, reorg
        self.calls, self.blocks = 0, 0

    def get(self, method, params):
        self.calls += 1
        if method == "eth_chainId":
            return "0x38" if self.wrong_chain else "0x61"
        if method == "eth_getBlockByNumber":
            self.blocks += 1
            return {"number": "0xc8", "hash": "0x" + ("33" if self.reorg and self.blocks > 1 else "44") * 32,
                    "timestamp": "0x123456"}
        if method == "eth_getCode":
            return self.code
        raise AssertionError("Unexpected RPC operation: " + method)


class Patching(unittest.TestCase):
    def test_only_expected_owner_slots_change_and_complete_tail_is_preserved(self):
        template, refs, declarations, expected = fixture()
        runtime, rows = r.patch_runtime(template, refs, declarations, expected)
        self.assertEqual(runtime[1:33], bytes.fromhex(OWNER[2:].zfill(64)))
        self.assertEqual(runtime[:1] + runtime[33:], template[:1] + template[33:])
        self.assertEqual(rows[0]["qualifiedName"], DECLARATION)
        r.require_runtime(runtime, "0x" + runtime.hex())

    def test_changed_opcode_immutable_metadata_and_truncation_are_rejected(self):
        runtime, _ = r.patch_runtime(*fixture())
        for offset in (0, 20, len(runtime) - 3, len(runtime) - 1):
            altered = bytearray(runtime)
            altered[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(r.Error):
                r.require_runtime(runtime, "0x" + altered.hex())
        with self.assertRaises(r.Error):
            r.require_runtime(runtime, "0x" + runtime[:-1].hex())

    def test_wrong_expected_owner_cannot_match_observed_runtime(self):
        template, refs, declarations, expected = fixture()
        observed, _ = r.patch_runtime(template, refs, declarations, expected)
        wrong, _ = r.patch_runtime(template, refs, declarations, {DECLARATION: BROADCASTER})
        with self.assertRaises(r.Error):
            r.require_runtime(wrong, "0x" + observed.hex())

    def test_unknown_missing_ast_and_nonzero_placeholder_rejected(self):
        template, refs, declarations, expected = fixture()
        for decl, exp in (({}, expected), (declarations, {})):
            with self.assertRaises(r.Error):
                r.patch_runtime(template, refs, decl, exp)
        changed = bytearray(template)
        changed[3] = 1
        with self.assertRaises(r.Error):
            r.patch_runtime(bytes(changed), refs, declarations, expected)

    def test_overlap_wrong_width_metadata_range_and_noncanonical_value_rejected(self):
        template, refs, declarations, expected = fixture()
        invalid = [
            {"17": [{"start": 1, "length": 31}]},
            {"17": [{"start": 3, "length": 32}]},
            {"17": [{"start": 1, "length": 32}, {"start": 1, "length": 32}]},
        ]
        for item in invalid:
            with self.subTest(item=item), self.assertRaises(r.Error):
                r.patch_runtime(template, item, declarations, expected)
        for value in (-1, 2**256, True, "0x1234"):
            with self.subTest(value=value), self.assertRaises(r.Error):
                r.encoded_word(value)

    def test_short_strings_follow_pinned_oz_bytes_and_length_encoding(self):
        self.assertEqual(r.short_string("ATP"), "0x" + "415450" + "00" * 28 + "03")
        self.assertEqual(r.short_string("2.4.0"), "0x" + "322e342e30" + "00" * 26 + "05")
        with self.assertRaises(r.Error):
            r.short_string("x" * 32)

    def test_header_only_build_info_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "header.json"
            path.write_text(json.dumps({"id": "header", "source_id_to_path": {}, "language": "Solidity"}))
            with self.assertRaisesRegex(r.Error, "Full compiler input/output"):
                r.load_build(str(path), r.v.sha256(path))


class ExpectedValues(unittest.TestCase):
    def test_all_sixteen_modules_have_reviewed_expected_mapping(self):
        modules = {name: "0x" + f"{i:040x}" for i, name in enumerate(r.v.MODULES, 100)}
        inputs = {name: "0x" + f"{i:040x}" for i, name in enumerate(r.v.ADDRESS_INPUTS, 1)}
        hash_calls = []
        def fake_words(values):
            hash_calls.append(values)
            return "0x" + "ab" * 32
        with patch.object(r.v, "cast", return_value="0x" + "cd" * 32), patch.object(r.v, "hash_words", side_effect=fake_words):
            mappings = {name: r.expected_immutables(name, inputs, modules) for name in r.v.MODULES}
        self.assertEqual(set(mappings), set(r.MODULE_SOURCES))
        acm = mappings["ArbitrationCaseManager"]
        eip = {key.rsplit(".", 1)[1]: value for key, value in acm.items() if ":EIP712." in key}
        self.assertEqual(set(eip), {"_cachedDomainSeparator", "_cachedChainId", "_cachedThis", "_hashedName",
                                   "_hashedVersion", "_name", "_version"})
        self.assertEqual(eip["_cachedChainId"], 97)
        self.assertEqual(eip["_cachedThis"], modules["ArbitrationCaseManager"])
        self.assertIn(["0x" + "cd" * 32, "0x" + "cd" * 32, "0x" + "cd" * 32,
                       97, modules["ArbitrationCaseManager"]], hash_calls)
        factory = mappings["SessionExecutorFactory"]
        self.assertEqual(factory[r.MODULE_SOURCES["SessionExecutorFactory"] + ":SessionExecutorFactory.implementation"],
                         modules["SessionExecutor"])
        self.assertEqual(mappings["SIN"], {})
        self.assertEqual(mappings["IntentValidator"], {})
        self.assertEqual(mappings["ProtocolConfigRegistry"], {})
        self.assertEqual(mappings["SessionExecutor"], {})

    def test_helper_schema_independent_of_protocol_and_rejects_bad_control(self):
        self.assertEqual(len(r.validate_helpers(helpers())["wallets"]), 3)
        for change in ("chain", "owner", "same-controller", "duplicate", "extra"):
            data = helpers()
            if change == "chain": data["chainId"] = 56
            elif change == "owner": data["owner"] = r.v.ZERO
            elif change == "same-controller": data["owner"] = BROADCASTER
            elif change == "duplicate": data["wallets"]["caseAuthority"] = data["wallets"]["sineraApprovalAuthority"]
            else: data["privateKey"] = "DO_NOT_READ"
            with self.subTest(change=change), self.assertRaises(r.Error):
                r.validate_helpers(data)

    def test_bundle_rejects_partial_protocol_or_missing_hashes(self):
        record = {"artifact": "a.json", "artifactSHA256": "1" * 64,
                  "buildInfo": "b.json", "buildInfoSHA256": "2" * 64}
        valid = {"schemaVersion": 1, "helper": record, "modules": {}}
        r.validate_bundle(valid, False)
        with self.assertRaises(r.Error):
            r.validate_bundle(valid, True)
        changed = copy.deepcopy(valid)
        changed["modules"] = {"SIN": record}
        with self.assertRaises(r.Error):
            r.validate_bundle(changed, False)
        changed = copy.deepcopy(valid)
        changed["helper"]["artifactSHA256"] = ""
        with self.assertRaises(r.Error):
            r.validate_bundle(changed, False)


class FinalizedReadback(unittest.TestCase):
    def test_exact_three_helper_runtimes_at_pinned_finalized_block(self):
        runtime, _ = r.patch_runtime(*fixture())
        rows = [{"name": key, "address": value, "expectedRuntime": runtime} for key, value in helpers()["wallets"].items()]
        result = r.verify_finalized(FakeRpc("0x" + runtime.hex()), rows, 120)
        self.assertEqual(len(result["runtimeChecks"]), 3)
        self.assertEqual(result["block"]["number"], "0xc8")

    def test_wrong_chain_changed_runtime_reorg_and_unfinalized_block_rejected(self):
        runtime, _ = r.patch_runtime(*fixture())
        rows = [{"name": "fixture", "address": OWNER, "expectedRuntime": runtime}]
        for rpc, minimum, requested in ((FakeRpc("0x" + runtime.hex(), wrong_chain=True), 120, None),
                                         (FakeRpc("0x00"), 120, None),
                                         (FakeRpc("0x" + runtime.hex(), reorg=True), 120, None),
                                         (FakeRpc("0x" + runtime.hex()), 120, 201),
                                         (FakeRpc("0x" + runtime.hex()), 201, None)):
            with self.subTest(minimum=minimum, requested=requested), self.assertRaises(r.Error):
                r.verify_finalized(rpc, rows, minimum, requested)

    def test_actual_frozen_support_artifact_ast_maps_owner_without_compiling(self):
        evidence = HERE / "support/runs/20260920T142710045882Z/work"
        artifact = evidence / "out/BscTestnetAuthorityWallet.sol/BscTestnetAuthorityWallet.json"
        build = evidence / "out/build-info/5b3852d2d2f54994.json"
        record = {"artifact": str(artifact), "artifactSHA256": r.v.sha256(artifact),
                  "buildInfo": str(build), "buildInfoSHA256": r.v.sha256(build)}
        template, references, declarations, bindings = r.load_artifact(record, HERE, r.HELPER_CONTRACT, r.HELPER_SOURCE)
        runtime, rows = r.patch_runtime(template, references, declarations,
                                       r.expected_immutables(r.HELPER_CONTRACT, {}, {}, OWNER))
        self.assertEqual(len(runtime), 1200)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["qualifiedName"], DECLARATION)
        self.assertEqual(len(rows[0]["offsets"]), 3)
        self.assertEqual(runtime[-53:], template[-53:])
        self.assertIn(r.HELPER_SOURCE, bindings)


if __name__ == "__main__":
    unittest.main()
