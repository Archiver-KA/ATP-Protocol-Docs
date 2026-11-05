"""Pure/fake-RPC runtime linkage checks. No compiler, EVM, signer, real RPC or broadcast."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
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
        sin_eip = {key.rsplit(".", 1)[1]: value for key, value in mappings["SIN"].items()}
        self.assertEqual(set(sin_eip), set(eip))
        self.assertEqual(sin_eip["_cachedThis"], modules["SIN"])
        self.assertEqual(sin_eip["_cachedChainId"], 97)
        self.assertEqual(sin_eip["_name"], "0x" + "53696e657261" + "00" * 25 + "06")
        self.assertEqual(sin_eip["_version"], "0x31" + "00" * 30 + "01")
        self.assertEqual(mappings["IntentValidator"], {})
        self.assertEqual(mappings["ProtocolConfigRegistry"], {})
        self.assertEqual(mappings["SessionExecutor"], {})

    def test_sin_and_acm_use_exact_distinct_constructor_domains(self):
        modules = {name: "0x" + f"{i:040x}" for i, name in enumerate(r.v.MODULES, 100)}
        inputs = {name: "0x" + f"{i:040x}" for i, name in enumerate(r.v.ADDRESS_INPUTS, 1)}
        encoder = r.BoundKeccak()
        with r.bound_keccak(encoder):
            for module, name, version in (("SIN", "Sinera", "1"), ("ArbitrationCaseManager", "ATP", "2.4.0")):
                expected = r.expected_immutables(module, inputs, modules)
                prefix = r.EIP_SOURCE + ":EIP712."
                name_hash, version_hash = encoder("keccak", name), encoder("keccak", version)
                encoded = "0x" + "".join([encoder("keccak", r.DOMAIN_TYPE)[2:], name_hash[2:], version_hash[2:],
                                          f"{97:064x}", modules[module][2:].zfill(64)])
                self.assertEqual(expected[prefix + "_cachedDomainSeparator"], encoder("keccak", encoded))
                self.assertEqual(expected[prefix + "_hashedName"], name_hash)
                self.assertEqual(expected[prefix + "_hashedVersion"], version_hash)
                self.assertEqual(expected[prefix + "_cachedThis"], modules[module])
                self.assertEqual(expected[prefix + "_cachedChainId"], 97)
        self.assertEqual(encoder.binding(), encoder.before)

    def test_actual_protocol_artifacts_cover_every_immutable_and_sin_fail_closed(self):
        bundle = r.validate_bundle(r.v.load_json(HERE / "protocol-runtime-artifact-bundle.json"), True)
        inputs = r.v.validate_inputs(r.v.load_json(HERE / "public-inputs.json"))
        modules = r.v.validate_manifest(r.v.load_json(HERE / "deployment-manifest.json"))["modules"]
        encoder = r.BoundKeccak()
        with r.bound_keccak(encoder):
            for module in r.v.MODULES:
                template, refs, declarations, _ = r.load_artifact(bundle["modules"][module], HERE, module, r.MODULE_SOURCES[module])
                expected = r.expected_immutables(module, inputs, modules)
                actual = {declarations[identifier]["qualifiedName"] for identifier in refs}
                self.assertEqual(set(expected), actual, module)
                runtime, patches = r.patch_runtime(template, refs, declarations, expected)
                self.assertEqual(len(runtime), len(template))
                tail = 2 + int.from_bytes(template[-2:], "big")
                self.assertEqual(runtime[-tail:], template[-tail:])
                if module != "SIN":
                    continue
                self.assertEqual(len(patches), 7)
                with self.assertRaisesRegex(r.Error, "Unreviewed immutable declaration"):
                    r.patch_runtime(template, refs, declarations, {})
                for key in actual:
                    missing = dict(expected)
                    del missing[key]
                    with self.subTest(missing=key), self.assertRaisesRegex(r.Error, "Unreviewed immutable declaration"):
                        r.patch_runtime(template, refs, declarations, missing)
                    altered = dict(expected)
                    altered[key] = "0x" + (int.from_bytes(r.encoded_word(expected[key]), "big") ^ 1).to_bytes(32, "big").hex()
                    wrong, _ = r.patch_runtime(template, refs, declarations, altered)
                    with self.subTest(changed=key), self.assertRaisesRegex(r.Error, "Complete runtime bytecode mismatch"):
                        r.require_runtime(runtime, "0x" + wrong.hex())
        self.assertEqual(encoder.binding(), encoder.before)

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

    def test_finalized_block_fields_are_typed_before_runtime_read(self):
        for field, value in (("number", True), ("number", "0x00"), ("hash", "provider-text"),
                             ("hash", "0x" + "00" * 32), ("timestamp", "provider-text"),
                             ("timestamp", {}), ("timestamp", "0x" + "1" + "0" * 64)):
            rpc = FakeRpc("0x00")
            original = rpc.get
            def changed(method, params, field=field, value=value):
                self.assertNotEqual(method, "eth_getCode")
                result = original(method, params)
                return {**result, field: value} if method == "eth_getBlockByNumber" else result
            rpc.get = changed
            with self.subTest(field=field, value=value), self.assertRaises(r.Error):
                r.verify_finalized(rpc, [{"name": "fixture", "address": OWNER, "expectedRuntime": b"\x00"}], 120)

    def test_pinned_recheck_rejects_changed_height_or_timestamp_with_same_hash(self):
        for field, value in (("number", "0xc9"), ("timestamp", "0x123457")):
            rpc = FakeRpc("0x00")
            original = rpc.get
            def changed(method, params, field=field, value=value):
                result = original(method, params)
                return {**result, field: value} if method == "eth_getBlockByNumber" and params[0] != "finalized" else result
            rpc.get = changed
            with self.subTest(field=field), self.assertRaises(r.Error):
                r.verify_finalized(rpc, [{"name": "fixture", "address": OWNER, "expectedRuntime": b"\x00"}], 120)

    def test_historical_finalized_read_rechecks_target_and_observed_finalized_head(self):
        rpc = FakeRpc("0x00")
        original = rpc.get
        selectors = []
        def historical(method, params):
            result = original(method, params)
            if method == "eth_getBlockByNumber":
                selectors.append(params[0])
                number = "0xc8" if params[0] == "finalized" else params[0]
                return {**result, "number": number, "hash": "0x" + ("44" if number == "0xc8" else "55") * 32}
            return result
        rpc.get = historical
        result = r.verify_finalized(rpc, [{"name": "fixture", "address": OWNER, "expectedRuntime": b"\x00"}], 120, 180)
        self.assertEqual(result["block"]["number"], "0xb4")
        self.assertEqual(selectors, ["finalized", "0xb4", "0xb4", "0xc8"])
        def changed_head(method, params):
            result = historical(method, params)
            return {**result, "hash": "0x" + "66" * 32} if method == "eth_getBlockByNumber" and params[0] == "0xc8" else result
        rpc.get = changed_head
        with self.assertRaises(r.Error):
            r.verify_finalized(rpc, [{"name": "fixture", "address": OWNER, "expectedRuntime": b"\x00"}], 120, 180)

    def test_rpc_quantities_and_block_bounds_reject_booleans_negative_and_overflow(self):
        for value in (True, 1, None, "1", "0x", "0x01", "0x-1", "0x" + "1" + "0" * 64):
            with self.subTest(value=value), self.assertRaises(r.Error):
                r.quantity(value)
        for minimum, requested in ((True, None), (0, None), (-1, None), (120, True)):
            with self.subTest(minimum=minimum, requested=requested), self.assertRaises(r.Error):
                r.verify_finalized(FakeRpc("0x00"), [], minimum, requested)


class EncoderBinding(unittest.TestCase):
    def test_absolute_encoder_scrubbed_env_and_before_after_binding(self):
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            tool = Path(directory) / "cast.exe"
            tool.write_bytes(b"fake-only-local-encoder")
            def fake_run(command, **kwargs):
                calls.append((command, kwargs))
                value = "cast fake fixture" if command[1:] == ["--version"] else "0x" + "ab" * 32
                return SimpleNamespace(returncode=0, stdout=value)
            with patch.object(r.shutil, "which", return_value=str(tool)), \
                    patch.object(r.subprocess, "run", side_effect=fake_run), \
                    patch.dict(os.environ, {"BSC_TESTNET_RPC_URL": "https://fake.invalid/secret",
                                           "DEPLOYER_PRIVATE_KEY": "fake-secret", "FOUNDRY_CONFIG": "unbound"}):
                encoder = r.BoundKeccak()
                self.assertEqual(encoder("keccak", "ATP"), "0x" + "ab" * 32)
                self.assertEqual(encoder.binding(), encoder.before)
            for command, kwargs in calls:
                self.assertEqual(command[0], str(tool.resolve()))
                for key in ("BSC_TESTNET_RPC_URL", "DEPLOYER_PRIVATE_KEY", "FOUNDRY_CONFIG", "PATH"):
                    self.assertNotIn(key, kwargs["env"])
                self.assertEqual(kwargs["timeout"], 20)

    def test_encoder_rejects_changed_binary_bad_output_and_nonlocal_operation(self):
        with tempfile.TemporaryDirectory() as directory:
            tool = Path(directory) / "cast.exe"
            tool.write_bytes(b"fake-binary")
            with patch.object(r.shutil, "which", return_value=str(tool)), \
                    patch.object(r.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout="cast fake fixture")):
                encoder = r.BoundKeccak()
                for args in (("send", "anything"), ("keccak",), ("keccak", "ATP", "extra")):
                    with self.subTest(args=args), self.assertRaises(r.Error):
                        encoder(*args)
                with self.assertRaises(r.Error):
                    encoder("keccak", "ATP")
                tool.write_bytes(b"changed-fake-binary")
                with self.assertRaises(r.Error):
                    encoder("keccak", "ATP")

    def test_bound_context_restores_original_and_hash_words_uses_bound_encoder(self):
        original = r.v.cast
        calls = []
        def fake_encoder(*args):
            calls.append(args)
            return "0x" + "ab" * 32
        with self.assertRaisesRegex(RuntimeError, "fixture"):
            with r.bound_keccak(fake_encoder):
                self.assertEqual(r.v.hash_words([97]), "0x" + "ab" * 32)
                raise RuntimeError("fixture")
        self.assertIs(r.v.cast, original)
        self.assertEqual(calls, [("keccak", "0x" + r.v.word(97))])


if __name__ == "__main__":
    unittest.main()
