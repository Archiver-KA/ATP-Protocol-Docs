"""Read-only verifier regression tests; no RPC, signing, Forge or Solidity compilation."""

import importlib.util
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("v24_deployment_verifier", HERE / "verify_deployment.py")
v = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v)


def public_fixture():
    result = json.loads((HERE / "public-inputs.example.json").read_text())
    for index, name in enumerate(v.ADDRESS_INPUTS, 1):
        result["inputs"][name] = "0x" + f"{index:040x}"
    result["inputs"]["SIN_INITIAL_SUPPLY"] = "1000000000000000000000"
    for name, item in result["externalContracts"].items():
        item["runtimeKeccak256"] = "0x" + "12" * 32
        if "decimals" in item:
            item["decimals"] = 18
    return result


def manifest_fixture():
    result = json.loads((HERE / "deployment-manifest.example.json").read_text())
    result.update(deploymentFromBlock=100, deploymentToBlock=120, configId="0x" + "45" * 32)
    result["modules"] = {name: "0x" + f"{index:040x}" for index, name in enumerate(v.MODULES, 100)}
    return result


class InputValidation(unittest.TestCase):
    def test_example_fails_closed_until_resolved(self):
        with self.assertRaisesRegex(v.VerificationError, "Missing or invalid public inputs"):
            v.validate_inputs(v.load_json(HERE / "public-inputs.example.json"))

    def test_current_interface_and_non_six_decimal_tokens(self):
        inputs = v.validate_inputs(public_fixture())
        self.assertEqual(inputs["EXPECTED_CHAIN_ID"], "97")

    def test_rejects_unexpected_secret_field_without_disclosing_value(self):
        public = public_fixture()
        public["inputs"]["DEPLOYER_PRIVATE_KEY"] = "DO_NOT_ECHO_SECRET"
        with self.assertRaises(v.VerificationError) as raised:
            v.validate_inputs(public)
        self.assertNotIn("DO_NOT_ECHO_SECRET", str(raised.exception))

    def test_rejects_duplicate_member_even_if_other_roles_shared(self):
        public = public_fixture()
        public["inputs"]["ATP_AWARD_MEMBER_2"] = public["inputs"]["ATP_AWARD_MEMBER_1"]
        with self.assertRaisesRegex(v.VerificationError, "must be distinct"):
            v.validate_inputs(public)

    def test_rejects_duplicate_contract_authorities(self):
        public = public_fixture()
        public["inputs"]["ATP_CASE_AUTHORITY"] = public["inputs"]["ATP_SINERA_APPROVAL_AUTHORITY"]
        with self.assertRaisesRegex(v.VerificationError, "must be distinct"):
            v.validate_inputs(public)

    def test_broadcaster_cannot_retain_role_but_can_receive_tokens(self):
        public = public_fixture()
        public["inputs"]["ATP_COMPANY_TREASURY"] = public["inputs"]["EXPECTED_DEPLOYER"]
        v.validate_inputs(public)
        public["inputs"]["ATP_PAUSER"] = public["inputs"]["EXPECTED_DEPLOYER"]
        with self.assertRaisesRegex(v.VerificationError, "Broadcaster must not retain"):
            v.validate_inputs(public)

    def test_fee_wallet_may_equal_one_of_three_distinct_members(self):
        public = public_fixture()
        public["inputs"]["ATP_DISPUTE_FEE_TREASURY"] = public["inputs"]["ATP_AWARD_MEMBER_1"]
        v.validate_inputs(public)

    def test_rejects_wrong_chain_supply_overflow_and_missing_review(self):
        for key, value in (("EXPECTED_CHAIN_ID", "84532"), ("SIN_INITIAL_SUPPLY", "0"), ("SIN_INITIAL_SUPPLY", str(2**256))):
            public = public_fixture()
            public["inputs"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(v.VerificationError):
                v.validate_inputs(public)
        public = public_fixture()
        public["externalContracts"]["ATP_USDT"]["runtimeKeccak256"] = None
        with self.assertRaisesRegex(v.VerificationError, "Missing reviewed external"):
            v.validate_inputs(public)

    def test_duplicate_json_fields_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "public.json"
            path.write_text('{"inputs":{},"inputs":{}}')
            with self.assertRaisesRegex(v.VerificationError, "Duplicate field"):
                v.load_json(path)

    def test_manifest_requires_all_sixteen_distinct_modules(self):
        manifest = manifest_fixture()
        v.validate_manifest(manifest)
        manifest["modules"]["ArbitrationAwardAuthority"] = manifest["modules"]["ArbitrationCaseManager"]
        with self.assertRaisesRegex(v.VerificationError, "must be distinct"):
            v.validate_manifest(manifest)


class ReadOnlyBoundaries(unittest.TestCase):
    def test_rpc_cannot_submit_transactions(self):
        with patch.dict(v.os.environ, {"BSC_TESTNET_RPC_URL": "https://invalid.example.invalid"}), patch.object(v.urllib.request, "urlopen", side_effect=AssertionError("network must not run")):
            rpc = v.Rpc()
            with self.assertRaisesRegex(v.VerificationError, "Disallowed RPC"):
                rpc.get("eth_sendRawTransaction", ["0x"])

    def test_cast_cannot_sign_or_send(self):
        with patch.object(v.subprocess, "run", side_effect=AssertionError("subprocess must not run")):
            for operation in ("send", "wallet", "rpc", "call"):
                with self.subTest(operation=operation), self.assertRaisesRegex(v.VerificationError, "Disallowed cast"):
                    v.cast(operation)

    def test_full_runtime_hash_uses_stdin_without_truncation(self):
        from types import SimpleNamespace
        runtime = "0x" + "ab" * 24480
        expected = "0x" + "12" * 32
        v.cast.cache_clear()
        with patch.object(v.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout=expected)) as run:
            self.assertEqual(v.cast("keccak", runtime), expected)
            self.assertEqual(run.call_args.args[0], ["cast", "keccak"])
            self.assertEqual(run.call_args.kwargs["input"], runtime)
        v.cast.cache_clear()

    def test_stdin_keccak_known_empty_and_text_vectors(self):
        self.assertEqual(v.cast("keccak", "0x"), "0xc5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
        self.assertEqual(v.cast("keccak", "hello"), "0x1c8aff950685c2ed4bc3174f3472287b56d9517b9c948127319a09a7a36deac8")

    def test_keccak_rejects_missing_or_extra_data(self):
        with patch.object(v.subprocess, "run", side_effect=AssertionError("subprocess must not run")):
            for args in (("keccak",), ("keccak", "0x", "extra")):
                with self.subTest(args=args), self.assertRaisesRegex(v.VerificationError, "exactly one"):
                    v.cast(*args)

    def test_offline_runs_without_rpc_or_cast_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, output = Path(temporary) / "inputs.json", Path(temporary) / "result.json"
            source.write_text(json.dumps(public_fixture()))
            args = ["--inputs", str(source), "--offline", "--output", str(output)]
            with patch.object(v, "Rpc", side_effect=AssertionError("RPC must not run")), patch.object(v, "cast", side_effect=AssertionError("cast must not run")):
                self.assertEqual(v.main(args), 0)
                result = json.loads(output.read_text())
                self.assertEqual(result["scope"], "OFFLINE_PUBLIC_INPUTS")
                self.assertEqual(result["checks"], [])
                with self.assertRaisesRegex(v.VerificationError, "already exists"):
                    v.main(args)


class AbiAndSourceCompatibility(unittest.TestCase):
    def test_strict_abi_rejects_noncanonical_values(self):
        for raw, kind in (("0x" + v.word(2), "bool"), ("0x" + v.word(2**160), "address"), ("0x1234", "uint"), ("0x" + v.word(64) + v.word(0), "string")):
            with self.subTest(kind=kind), self.assertRaises(v.VerificationError):
                v.decode(raw, kind)
        self.assertTrue(v.decode("0x" + v.word(1), "bool"))
        self.assertEqual(v.decode("0x" + v.word(32) + v.word(5) + "322e342e30" + "00" * 27, "string"), "2.4.0")

    def test_active_status_and_hash_domains_match_current_source(self):
        types = (v.ROOT / "src/types/ATPTypes.sol").read_text()
        members = re.search(r"enum ConfigStatus\s*\{([^}]+)\}", types).group(1)
        self.assertEqual([member.strip() for member in members.split(",")].index("ACTIVE"), 1)
        constants = (v.ROOT / "src/libraries/ATPConstants.sol").read_text()
        self.assertIn('keccak256("ATP_CONFIG_ID_V2_4")', constants)
        hashing = (v.ROOT / "src/libraries/ATPHashing.sol").read_text()
        self.assertIn(v.PROFILE_TYPE, hashing)
        authority = (v.ROOT / "src/resolution/ArbitrationAwardAuthority.sol").read_text()
        self.assertIn(v.COMMITTEE_TYPE, authority)

    def test_committee_static_encoding_matches_cast_abi_encoder(self):
        members = ["0x" + f"{index:040x}" for index in (1, 2, 3)]
        typehash = v.cast("keccak", v.COMMITTEE_TYPE)
        manually = v.hash_words([typehash, *members, 2])
        encoded = v.cast("abi-encode", "f(bytes32,address,address,address,uint256)", typehash, *members, "2")
        self.assertEqual(manually, v.cast("keccak", encoded))

    def test_readback_calls_exist_in_current_build_abis(self):
        # ABI artifacts are validation input only. This does not compile or treat those
        # artifacts as source/runtime proof; the frozen release verifier binds them separately.
        calls = []
        class Capture:
            def code(self, name, target):
                return {"address": target}
            def call(self, name, target, signature, kind, expected, *args):
                calls.append((target, signature))
            def equal(self, *args):
                pass
        manifest = v.validate_manifest(manifest_fixture())
        v.state_readback(Capture(), v.validate_inputs(public_fixture()), manifest)
        by_address = {address: name for name, address in manifest["modules"].items()}
        for target, signature in sorted(set(calls)):
            module = by_address[target]
            artifact = v.ROOT / "out" / (module + ".sol") / (module + ".json")
            if not artifact.exists():
                self.fail("Current ABI artifact missing: " + str(artifact.relative_to(v.ROOT)))
            abi = json.loads(artifact.read_text())["abi"]
            signatures = {item["name"] + "(" + ",".join(argument["type"] for argument in item["inputs"]) + ")" for item in abi if item["type"] == "function"}
            self.assertIn(signature, signatures, module)


class BatchedReadback(unittest.TestCase):
    def rpc(self):
        rpc = object.__new__(v.Rpc)
        rpc._url, rpc.calls = "https://example.invalid", 0
        return rpc

    def response(self, payload):
        import io
        return io.BytesIO(json.dumps(payload).encode())

    def calls(self):
        return [({"to": "0x" + "11" * 20, "data": "0x12345678"}, "0x123") for _ in range(2)]

    def test_batch_reorders_by_exact_id_and_preserves_pinned_block(self):
        payload = [{"jsonrpc": "2.0", "id": 2, "result": "0x02"}, {"jsonrpc": "2.0", "id": 1, "result": "0x01"}]
        rpc = self.rpc()
        with patch.object(v.urllib.request, "urlopen", return_value=self.response(payload)) as open_request:
            self.assertEqual(rpc.batch_calls(self.calls()), ["0x01", "0x02"])
            sent = json.loads(open_request.call_args.args[0].data)
            self.assertEqual([row["method"] for row in sent], ["eth_call"] * 2)
            self.assertEqual([row["params"][1] for row in sent], ["0x123"] * 2)
            self.assertEqual(rpc.calls, 2)

    def test_bad_batch_responses_never_become_check_results(self):
        valid = {"jsonrpc": "2.0", "id": 1, "result": "0x01"}
        for payload in ([valid], [valid, valid], [valid, {**valid, "id": 3}],
                        [valid, {**valid, "id": True}], [valid, {**valid, "id": 2, "error": {"message": "private"}}],
                        [valid, {**valid, "id": 2, "result": None}], [valid, {**valid, "id": 2, "result": "0x1"}],
                        [valid, {**valid, "id": 2, "jsonrpc": "1.0"}]):
            with self.subTest(payload=payload), patch.object(v.urllib.request, "urlopen", return_value=self.response(payload)):
                with self.assertRaises(v.VerificationError):
                    self.rpc().batch_calls(self.calls())

    def test_invalid_batch_requests_never_reach_network(self):
        for calls in ([], self.calls() * 51, [({"to": "0x" + "11" * 20, "data": "0x", "value": "0x1"}, "0x123")],
                      [({"to": "0x" + "11" * 20, "data": "0x"}, "latest")]):
            with self.subTest(calls=calls), patch.object(v.urllib.request, "urlopen", side_effect=AssertionError("no network")):
                with self.assertRaises(v.VerificationError):
                    self.rpc().batch_calls(calls)

    def test_checks_keep_order_and_compare_decoded_actual_values(self):
        class Rpc:
            def __init__(self):
                self.sizes = []
            def batch_calls(self, calls):
                self.sizes.append(len(calls))
                return ["0x" + v.word(1) for _ in calls]
        rpc = Rpc()
        checks = v.BatchedChecks(rpc, {"number": "0x123"}, 2)
        with patch.object(v, "cast", return_value="0x12345678"):
            checks.call("first", "0x" + "11" * 20, "paused()", "bool", True)
            checks.equal("middle", 7, 7)
            checks.call("second", "0x" + "11" * 20, "paused()", "bool", False)
            checks.call("third", "0x" + "11" * 20, "count()", "uint", 1)
        checks.flush()
        self.assertEqual([row["check"] for row in checks.rows], ["first", "middle", "second", "third"])
        self.assertEqual([row["pass"] for row in checks.rows], [True, True, False, True])
        self.assertEqual(rpc.sizes, [2, 1])
        self.assertEqual(checks.pending, [])


if __name__ == "__main__":
    unittest.main()
