"""Offline fixture controls and one read-only real helper artifact regression."""
import copy
import hashlib
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("atp_creation_tests", HERE / "check_creation_inputs.py")
c = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(c)
OWNER = "0x" + "11" * 20
BROADCASTER = "0x" + "22" * 20


def fixture_address(sender, nonce):
    # Deliberately fake hash for transaction-shape controls; real Keccak checked separately.
    return "0x" + hashlib.sha256(c.create_rlp(sender, nonce)).hexdigest()[-40:]


def fixture(stage="helpers"):
    rows = []
    names = [c.r.HELPER_CONTRACT] * 3 if stage == "helpers" else c.ORDER
    for name in names:
        nonce = 12 + len(rows)
        target = fixture_address(BROADCASTER, nonce)
        rows.append({"kind": "CREATE", "contract": name, "address": target, "from": BROADCASTER,
                     "to": None, "nonce": nonce, "valueWei": "0", "input": "0x6000"})
        if name == "AtomCore":
            # Both calls consume a broadcaster nonce before EscrowVault is created.
            for _ in range(2):
                rows.append({"kind": "CALL", "contract": name, "address": target, "from": BROADCASTER,
                             "to": target, "nonce": 12 + len(rows), "valueWei": "0", "input": "0x01020304"})
    return {"schemaVersion": 1, "protocolVersion": "2.4.0", "chainId": 97, "stage": stage,
            "status": "SIMULATION_READY_FOR_REVIEW", "broadcaster": BROADCASTER, "owner": OWNER,
            "preflight": {"nonce": 12}, "transactions": rows}


def public_inputs():
    values = {key: "0x" + f"{index:040x}" for index, key in enumerate(c.v.ADDRESS_INPUTS, 100)}
    values.update(EXPECTED_DEPLOYER=BROADCASTER, EXPECTED_CHAIN_ID="97", SIN_INITIAL_SUPPLY="123456789")
    return values


class ShapeControls(unittest.TestCase):
    def test_rlp_zero_127_128_256_boundaries(self):
        prefix = "94" + BROADCASTER[2:]
        for nonce, suffix, lead in ((0, "80", "d6"), (1, "01", "d6"), (127, "7f", "d6"),
                                    (128, "8180", "d7"), (256, "820100", "d8")):
            self.assertEqual(c.create_rlp(BROADCASTER, nonce).hex(), lead + prefix + suffix)
        for nonce in (-1, True, 2**64):
            with self.assertRaises(c.Error):
                c.create_rlp(BROADCASTER, nonce)

    def test_real_keccak_three_public_simulation_addresses(self):
        sender = "0x181900c2a330207f8f2b1659d08bb589a474a17f"
        expected = ["0xc468f5143458327bb905f316d9c5c739653c41f2", "0x9a3ad0067dae41be6cab518af5aaee39cddafe3a",
                    "0xfe48a0d450f1acc9c857dbb52d833277f86cbee6"]
        encoder = c.r.BoundKeccak()
        with c.r.bound_keccak(encoder):
            self.assertEqual([c.create_address(sender, nonce) for nonce in (12, 13, 14)], expected)
        self.assertEqual(encoder.binding(), encoder.before)

    def test_three_helpers_and_finalized_helper_report_shape(self):
        report = fixture()
        for status in ("SIMULATION_READY_FOR_REVIEW", "HELPERS_FINALIZED_OWNER_READBACK_COMPLETE"):
            report["status"] = status
            rows, modules, internal = c.check_transactions(report, BROADCASTER, OWNER, address_fn=fixture_address)
            self.assertEqual((len(rows), modules, internal), (3, {}, None))

    def test_changed_nonce_address_sender_owner_chain_or_extra_creation_rejected(self):
        changes = [("nonce", 99), ("nonce", True), ("address", OWNER), ("from", OWNER),
                   ("to", OWNER), ("valueWei", "1"), ("contract", "SIN")]
        for key, value in changes:
            report = fixture()
            report["transactions"][1][key] = value
            with self.subTest(key=key), self.assertRaises(c.Error):
                c.check_transactions(report, BROADCASTER, OWNER, address_fn=fixture_address)
        for field, value in (("owner", BROADCASTER), ("chainId", 56), ("status", "FAILED")):
            report = fixture()
            report[field] = value
            with self.subTest(field=field), self.assertRaises(c.Error):
                c.check_transactions(report, BROADCASTER, OWNER, address_fn=fixture_address)
        report = fixture()
        report["transactions"].append(copy.deepcopy(report["transactions"][-1]))
        with self.assertRaises(c.Error):
            c.check_transactions(report, BROADCASTER, OWNER, address_fn=fixture_address)

    def test_protocol15_counts_interspersed_calls_and_internal_formula(self):
        report = fixture("protocol")
        rows, modules, internal = c.check_transactions(report, BROADCASTER, inputs=public_inputs(), address_fn=fixture_address)
        self.assertEqual(len(rows), 15)
        self.assertEqual(len(report["transactions"]), 17)
        self.assertEqual(rows[4]["nonce"], 18)
        self.assertEqual(len(modules), 16)
        self.assertEqual(modules["SessionExecutor"], fixture_address(modules["SessionExecutorFactory"], 1))
        self.assertEqual(internal["claim"], "ADDRESS_FORMULA_ONLY_NO_INTERNAL_TRACE")
        c.check_transactions(report, BROADCASTER, inputs=public_inputs(), manifest={"modules": modules}, address_fn=fixture_address)
        bad = dict(modules, SessionExecutor=OWNER)
        with self.assertRaises(c.Error):
            c.check_transactions(report, BROADCASTER, inputs=public_inputs(), manifest={"modules": bad}, address_fn=fixture_address)

    def test_protocol_creation_reorder_and_call_to_uncreated_target_rejected(self):
        for mutation in ("order", "target", "callnonce", "missing"):
            report = fixture("protocol")
            if mutation == "order":
                report["transactions"][0]["contract"] = "IntentValidator"
            elif mutation == "target":
                report["transactions"][4].update(address=OWNER, to=OWNER)
            elif mutation == "callnonce":
                report["transactions"][4]["nonce"] += 1
            else:
                report["transactions"].pop()
            with self.subTest(mutation=mutation), self.assertRaises(c.Error):
                c.check_transactions(report, BROADCASTER, inputs=public_inputs(), address_fn=fixture_address)


class ConstructorControls(unittest.TestCase):
    def test_all_reviewed_argument_orders_and_widths(self):
        i = public_inputs()
        m = {key: "0x" + f"{index:040x}" for index, key in enumerate(c.v.MODULES, 200)}
        expected = {
            "SIN": [i["SIN_INITIAL_HOLDER"], 123456789], "IntentValidator": [],
            "ProtocolConfigRegistry": [BROADCASTER, BROADCASTER],
            "AtomCore": [m["ProtocolConfigRegistry"], m["IntentValidator"]],
            "EscrowVault": [BROADCASTER, m["AtomCore"]], "AssetRegistry": [BROADCASTER, m["AtomCore"]],
            "DelegationManager": [BROADCASTER, m["AtomCore"]],
            "SettlementFeePolicy": [BROADCASTER, i["ATP_PAUSER"], m["EscrowVault"], m["SIN"],
                                    i["ATP_COMPANY_TREASURY"], i["ATP_ECOSYSTEM_TREASURY"], i["ATP_DISPUTE_FEE_TREASURY"]],
            "ArbitrationAwardAuthority": [i["ATP_AWARD_MEMBER_1"], i["ATP_AWARD_MEMBER_2"], i["ATP_AWARD_MEMBER_3"]],
            "ArbitrationCaseManager": [m["AtomCore"], i["ATP_SINERA_APPROVAL_AUTHORITY"], i["ATP_SINERA_EXECUTION_AUTHORITY"],
                                       i["ATP_CASE_AUTHORITY"], m["ArbitrationAwardAuthority"]],
            "SettlementEngine": [BROADCASTER, m["AtomCore"], m["EscrowVault"], m["AssetRegistry"], m["SettlementFeePolicy"]],
            "TimeExecutor": [m["AtomCore"]], "ATPMetadataRegistry": [m["AtomCore"]],
            "ATPReceipt": [m["AtomCore"], m["ATPMetadataRegistry"]],
            "SessionExecutorFactory": [m["AtomCore"], m["DelegationManager"]], "SessionExecutor": [],
            c.r.HELPER_CONTRACT: [OWNER],
        }
        for name, values in expected.items():
            types, actual = c.constructor_spec(name, i, m, BROADCASTER, OWNER)
            self.assertEqual(actual, values, name)
            wanted = ["address", "uint256"] if name == "SIN" else ["address"] * len(values)
            self.assertEqual(types, wanted)
            artifact = {"abi": [{"type": "constructor", "stateMutability": "nonpayable",
                                 "inputs": [{"type": item} for item in wanted]}], "bytecode": {"object": "0x6000"}}
            data = c.initcode(artifact, types, actual)
            self.assertEqual(len(data), 2 + 32 * len(values))
            if name == "SIN":
                self.assertEqual(int.from_bytes(data[-32:], "big"), 123456789)

    def test_constructor_abi_type_payable_duplicate_and_noncanonical_value_rejected(self):
        artifact = {"abi": [{"type": "constructor", "stateMutability": "nonpayable", "inputs": [{"type": "address"}]}],
                    "bytecode": {"object": "0x6000"}}
        for mutation in ("type", "payable", "duplicate", "value", "unresolved"):
            bad = copy.deepcopy(artifact)
            value = OWNER
            if mutation == "type":
                bad["abi"][0]["inputs"][0]["type"] = "bytes32"
            elif mutation == "payable":
                bad["abi"][0]["stateMutability"] = "payable"
            elif mutation == "duplicate":
                bad["abi"].append(bad["abi"][0])
            elif mutation == "value":
                value = "0x" + "11" * 32
            else:
                bad["bytecode"]["object"] = "__$library$__"
            with self.subTest(mutation=mutation), self.assertRaises(c.Error):
                c.initcode(bad, ["address"], [value])


class RealFrozenHelper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report_path = HERE / "driver-evidence/20260920T144852191513Z-simulate-helpers.json"
        out = c.r.ROOT / ".audit-tools/testnet-deployment-v24/20260920T144700125813Z-helpers/attempts/20260920T144852191513Z-simulate/out"
        artifact = out / "BscTestnetAuthorityWallet.sol/BscTestnetAuthorityWallet.json"
        build = out / "build-info/291f766f9ea6845b.json"
        cls.report = c.v.load_json(cls.report_path)
        cls.bundle = {"schemaVersion": 1, "modules": {}, "helper": {
            "artifact": str(artifact), "artifactSHA256": c.v.sha256(artifact),
            "buildInfo": str(build), "buildInfoSHA256": c.v.sha256(build)}}
        cls.encoder = c.r.BoundKeccak()

    def verify(self, report, bundle=None):
        with c.r.bound_keccak(self.encoder):
            return c.verify(report, bundle or self.bundle, HERE, self.report["broadcaster"], self.report["owner"])

    def test_real_three_complete_initcodes_and19_source_bindings(self):
        result = self.verify(self.report)
        self.assertEqual(len(result["outerCreates"]), 3)
        self.assertEqual(len(result["compilerSources"]), 19)
        self.assertTrue(all(row["pass"] for row in result["outerCreates"]))
        self.assertEqual(self.encoder.binding(), self.encoder.before)

    def test_changed_opcode_metadata_constructor_trailing_and_truncation_rejected(self):
        original = c.r.bytecode(self.report["transactions"][0]["input"])
        candidates = []
        for index in (0, len(original) - 33, len(original) - 1):
            value = bytearray(original)
            value[index] ^= 1
            candidates.append(bytes(value))
        candidates += [original + b"\0", original[:-1]]
        for value in candidates:
            report = copy.deepcopy(self.report)
            report["transactions"][0]["input"] = "0x" + value.hex()
            with self.subTest(length=len(value)), self.assertRaises(c.Error):
                self.verify(report)

    def test_wrong_artifact_and_build_hash_rejected(self):
        for field in ("artifactSHA256", "buildInfoSHA256"):
            bundle = copy.deepcopy(self.bundle)
            bundle["helper"][field] = "0" * 64
            with self.subTest(field=field), self.assertRaises(c.Error):
                self.verify(self.report, bundle)


if __name__ == "__main__":
    unittest.main(verbosity=2)
