"""Local adversarial checks; no provider or encoder is invoked."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import verify_role_history as history


ROLE = "0x" + "11" * 32
ADMIN = "0x" + "22" * 32
HASH = "0x" + "33" * 32
TX = "0x" + "44" * 32
SIGNATURE = "0x" + "55" * 32
ACCOUNT = "0x" + "66" * 20
TARGET = "0x" + "77" * 20
SENDER = "0x" + "88" * 20


def event(kind="grant", index=0, **changes):
    result = {"module": "Vault", "address": TARGET, "kind": kind, "role": ROLE,
              "blockNumber": 10, "blockHash": HASH, "transactionHash": TX,
              "transactionIndex": 0, "logIndex": index, "account": ACCOUNT, "sender": SENDER}
    result.update(changes)
    return result


def raw_log():
    return {"address": TARGET, "removed": False, "data": "0x",
            "topics": [SIGNATURE, ROLE, "0x" + "0" * 24 + ACCOUNT[2:], "0x" + "0" * 24 + SENDER[2:]],
            "blockNumber": "0xa", "blockHash": HASH, "transactionHash": TX,
            "transactionIndex": "0x0", "logIndex": "0x0"}


def receipt():
    return {"transactionHash": TX, "blockNumber": "0xa", "blockHash": HASH,
            "transactionIndex": "0x0", "status": "0x1", "logs": [raw_log()]}


class RoleHistoryTests(unittest.TestCase):
    def test_grant_revoke_regrant_ordered_by_chain_location(self):
        members, _, observed = history.reconstruct([event("grant", 2), event("revoke", 1), event()])
        self.assertEqual(members[("Vault", ROLE)], {ACCOUNT})
        self.assertEqual(observed[("Vault", ROLE)], {ACCOUNT})

    def test_handoff_removes_deployer_and_retains_new_admin(self):
        events = [event(account=SENDER), event(index=1), event("revoke", 2, account=SENDER)]
        members, _, observed = history.reconstruct(events)
        self.assertEqual(members[("Vault", ROLE)], {ACCOUNT})
        self.assertEqual(observed[("Vault", ROLE)], {ACCOUNT, SENDER})

    def test_missing_grant_rejected(self):
        with self.assertRaisesRegex(history.base.VerificationError, "preceding grant"):
            history.reconstruct([event("revoke")])

    def test_duplicate_grant_rejected(self):
        with self.assertRaisesRegex(history.base.VerificationError, "Duplicate grant"):
            history.reconstruct([event(), event(index=1)])

    def test_duplicate_log_location_rejected_across_modules(self):
        with self.assertRaisesRegex(history.base.VerificationError, "Duplicate log"):
            history.reconstruct([event(), event(module="Assets")])

    def test_inconsistent_block_or_transaction_rejected(self):
        for changes in ({"blockHash": ADMIN}, {"transactionIndex": 1}):
            with self.subTest(changes=changes), self.assertRaisesRegex(history.base.VerificationError, "identity"):
                history.reconstruct([event(), event(index=1, account=SENDER, **changes)])

    def test_admin_chain_requires_previous_admin(self):
        first = event("admin", previousAdmin=history.base.ZERO_HASH, newAdmin=ADMIN)
        _, admins, _ = history.reconstruct([first])
        self.assertEqual(admins[("Vault", ROLE)], ADMIN)
        second = event("admin", 1, previousAdmin=history.base.ZERO_HASH, newAdmin=HASH)
        with self.assertRaisesRegex(history.base.VerificationError, "discontinuous"):
            history.reconstruct([first, second])

    def test_valid_log_decodes_exact_addresses(self):
        decoded = history.normalize_log(raw_log(), {SIGNATURE: "grant"}, {TARGET: "Vault"}, 10, 10)
        self.assertEqual(decoded, event())

    def test_malformed_or_removed_log_rejected(self):
        for change in ({"removed": True}, {"removed": None}, {"data": "0x00"},
                       {"address": ACCOUNT}, {"blockNumber": "0xb"}, {"logIndex": "0x00"},
                       {"topics": [SIGNATURE, ROLE]}, {"transactionHash": history.base.ZERO_HASH}):
            raw = raw_log()
            raw.update(change)
            with self.subTest(change=change), self.assertRaises(history.base.VerificationError):
                history.normalize_log(raw, {SIGNATURE: "grant"}, {TARGET: "Vault"}, 10, 10)

    def test_dirty_address_padding_rejected(self):
        raw = raw_log()
        raw["topics"][2] = "0x01" + "0" * 22 + ACCOUNT[2:]
        with self.assertRaisesRegex(history.base.VerificationError, "Noncanonical"):
            history.normalize_log(raw, {SIGNATURE: "grant"}, {TARGET: "Vault"}, 10, 10)

    def test_unknown_role_survives_reconstruction_for_allowlist_failure(self):
        unknown = "0x" + "ab" * 32
        members, _, _ = history.reconstruct([event(role=unknown)])
        self.assertEqual(members[("Vault", unknown)], {ACCOUNT})

    def test_rpc_allowlist_has_no_mutations(self):
        self.assertEqual(history.HistoryRpc.ALLOWED - history.base.Rpc.ALLOWED,
                         {"eth_getLogs", "eth_getTransactionReceipt", "eth_getTransactionByHash"})
        for method in ("eth_sendTransaction", "eth_sendRawTransaction", "eth_sign", "personal_unlockAccount"):
            self.assertNotIn(method, history.HistoryRpc.ALLOWED)

    def test_two_transaction_hashes_cannot_share_block_index(self):
        with self.assertRaisesRegex(history.base.VerificationError, "identity"):
            history.reconstruct([event(), event(index=1, transactionHash=ADMIN, account=SENDER)])

    def test_transaction_indices_cannot_reverse_global_log_order(self):
        with self.assertRaisesRegex(history.base.VerificationError, "log ordering"):
            history.reconstruct([event(transactionIndex=1),
                                 event(index=1, transactionHash=ADMIN, transactionIndex=0, account=SENDER)])

    def test_unknown_admin_only_role_is_retained(self):
        row = event("admin", previousAdmin=history.base.ZERO_HASH, newAdmin=ADMIN)
        members, admins, _ = history.reconstruct([row])
        self.assertIn(("Vault", ROLE), members)
        self.assertEqual(admins[("Vault", ROLE)], ADMIN)

    def test_receipt_outer_identity_matches_all_original_events(self):
        self.assertEqual(history.receipt_events(receipt(), [event()], {SIGNATURE: "grant"},
                                               {TARGET: "Vault"}, 10, 10), [event()])

    def test_receipt_outer_identity_mismatch_rejected(self):
        for field, value in (("transactionHash", ADMIN), ("blockHash", ADMIN),
                             ("blockNumber", "0xb"), ("transactionIndex", "0x1"), ("status", "0x0")):
            row = receipt()
            row[field] = value
            with self.subTest(field=field), self.assertRaises(history.base.VerificationError):
                history.receipt_events(row, [event()], {SIGNATURE: "grant"}, {TARGET: "Vault"}, 10, 10)

    def test_receipt_inner_identity_mismatch_rejected_including_unrelated_logs(self):
        for field, value in (("transactionHash", ADMIN), ("blockHash", ADMIN),
                             ("blockNumber", "0xb"), ("transactionIndex", "0x1"), ("removed", True)):
            row = receipt()
            row["logs"][0]["address"] = ACCOUNT  # Even a non-ATP log must belong to this receipt.
            row["logs"][0][field] = value
            with self.subTest(field=field), self.assertRaises(history.base.VerificationError):
                history.receipt_events(row, [event()], {SIGNATURE: "grant"}, {TARGET: "Vault"}, 10, 10)

    def test_receipt_duplicate_or_reversed_log_order_rejected(self):
        for first, second in ((0, 0), (2, 1)):
            row = receipt()
            row["logs"] = [raw_log(), raw_log()]
            for log, index in zip(row["logs"], (first, second)):
                log["logIndex"] = hex(index)
            with self.subTest(indices=(first, second)), self.assertRaisesRegex(history.base.VerificationError, "identity/order"):
                history.receipt_events(row, [event()], {SIGNATURE: "grant"}, {TARGET: "Vault"}, 10, 10)

    def test_receipt_additional_role_log_is_preserved_for_missing_event_check(self):
        row = receipt()
        other = raw_log()
        other["logIndex"] = "0x1"
        row["logs"].append(other)
        related = history.receipt_events(row, [event()], {SIGNATURE: "grant"}, {TARGET: "Vault"}, 10, 10)
        self.assertEqual(len(related), 2)
        checks = history.base.Checks(None, {})
        checks.equal("receiptEvents", related, [event()])
        self.assertFalse(checks.rows[0]["pass"])

    def test_canonical_block_number_is_checked_with_hash(self):
        self.assertEqual(history.validate_block({"number": "0xa", "hash": HASH}, 10), (10, HASH))
        with self.assertRaisesRegex(history.base.VerificationError, "number mismatch"):
            history.validate_block({"number": "0xb", "hash": HASH}, 10)

    def test_malformed_address_type_is_verification_error(self):
        row = raw_log()
        row["address"] = None
        with self.assertRaises(history.base.VerificationError):
            history.normalize_log(row, {SIGNATURE: "grant"}, {TARGET: "Vault"}, 10, 10)

    def test_bound_encoder_explicit_path_scrubbed_environment_and_hash_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "cast.exe"
            binary.write_bytes(b"synthetic-encoder")
            calls = []
            def local_only(command, **kwargs):
                calls.append((command, kwargs))
                value = "cast Version: synthetic\n" if command[1] == "--version" else HASH
                return subprocess.CompletedProcess(command, 0, value, "")
            with mock.patch.object(history.shutil, "which", return_value=str(binary)), \
                 mock.patch.object(history.subprocess, "run", side_effect=local_only), \
                 mock.patch.dict(history.os.environ, {"BSC_TESTNET_RPC_URL": "do-not-inherit", "PRIVATE_KEY": "do-not-inherit"}):
                encoder = history.BoundCast()
                self.assertEqual(encoder("keccak", "ROLE"), HASH)
                self.assertEqual(encoder.binding(), encoder.before)
                for command, kwargs in calls:
                    self.assertEqual(command[0], str(binary.resolve()))
                    self.assertNotIn("BSC_TESTNET_RPC_URL", kwargs["env"])
                    self.assertNotIn("PRIVATE_KEY", kwargs["env"])
                binary.write_bytes(b"changed-encoder")
                self.assertNotEqual(encoder.binding(), encoder.before)

    def test_bound_encoder_rejects_network_signing_and_malformed_output(self):
        encoder = object.__new__(history.BoundCast)
        encoder.cache = {}
        encoder._execute = mock.Mock(return_value="not-abi")
        for operation in ("call", "send", "wallet", "rpc"):
            with self.assertRaisesRegex(history.base.VerificationError, "Disallowed"):
                encoder(operation, "anything")
        encoder._execute.assert_not_called()
        with self.assertRaisesRegex(history.base.VerificationError, "invalid encoding"):
            encoder("keccak", "ROLE")

    def test_history_checks_use_only_supplied_bound_encoder(self):
        rpc = mock.Mock()
        rpc.get.side_effect = ["0x" + "0" * 63 + "1", "0x6000"]
        encoder = mock.Mock(side_effect=["0x12345678", HASH])
        checks = history.HistoryChecks(rpc, {"number": "0xa"}, encoder)
        with mock.patch.object(history.base, "cast", side_effect=AssertionError("unbound encoder used")):
            checks.call("role", TARGET, "hasRole(bytes32,address)", "bool", True, ROLE, ACCOUNT)
            checks.code("Vault", TARGET)
        self.assertTrue(all(row["pass"] for row in checks.rows))
        self.assertEqual(encoder.call_count, 2)


class CreationFreshnessTests(unittest.TestCase):
    @staticmethod
    def encoder(operation, value):
        if operation != "keccak":
            raise AssertionError("Unexpected fixture encoder operation")
        import hashlib
        return "0x" + hashlib.sha256(value.encode()).hexdigest()

    def fixture(self, module="EscrowVault"):
        inputs = {"EXPECTED_DEPLOYER": SENDER, "ATP_PAUSER": ACCOUNT}
        topic_map = {self.encoder("keccak", signature): kind for kind, signature in history.EVENTS.items()}
        inverse = {kind: topic for topic, kind in topic_map.items()}
        row = {"hash": TX, "from": SENDER, "to": None, "address": TARGET, "contract": module,
               "kind": "CREATE", "nonce": 7, "gasLimit": 100000, "gasPriceWei": "10", "input": "0x6000"}
        tx = {"hash": TX, "from": SENDER, "to": None, "nonce": "0x7", "chainId": "0x61",
              "value": "0x0", "gas": "0x186a0", "gasPrice": "0xa", "input": "0x6000",
              "blockNumber": "0xa", "blockHash": HASH, "transactionIndex": "0x0"}
        rec = {"transactionHash": TX, "from": SENDER, "to": None, "contractAddress": TARGET,
               "status": "0x1", "blockNumber": "0xa", "blockHash": HASH, "transactionIndex": "0x0",
               "gasUsed": "0x100", "effectiveGasPrice": "0xa", "logs": []}
        for index, expected in enumerate(history.constructor_role_events(module, inputs, self.encoder)):
            log = raw_log()
            if expected["kind"] == "admin":
                values = [expected["previousAdmin"], expected["newAdmin"]]
            else:
                values = ["0x" + "0" * 24 + expected[key][2:] for key in ("account", "sender")]
            log.update(topics=[inverse[expected["kind"]], expected["role"], *values], logIndex=hex(index))
            rec["logs"].append(log)
        block = {"number": "0xa", "hash": HASH, "transactions": [TX]}
        rpc = mock.Mock()
        def get(method, params):
            return {"eth_getTransactionByHash": tx, "eth_getTransactionReceipt": rec,
                    "eth_getBlockByNumber": block}[method]
        rpc.get.side_effect = get
        return inputs, topic_map, row, tx, rec, block, rpc

    def anchor(self, values, module="EscrowVault"):
        inputs, topics, row, _, _, _, rpc = values
        return history.anchor_creation(rpc, module, row, inputs, topics, {TARGET: module}, 9, 12, self.encoder)

    def test_all_six_exact_constructor_patterns_and_receipt_anchors(self):
        counts = {"ProtocolConfigRegistry": 4, "SettlementFeePolicy": 3, "EscrowVault": 1,
                  "AssetRegistry": 2, "DelegationManager": 1, "SettlementEngine": 1}
        for module, count in counts.items():
            values = self.fixture(module)
            anchor = self.anchor(values, module)
            self.assertEqual(len(anchor["constructorEvents"]), count)
            self.assertEqual(anchor["evidence"], "CANONICAL_SUCCESSFUL_OUTER_CREATE")
            self.assertNotIn("absentBeforeDeployment", anchor)
            history.require_creation_logs(anchor["constructorEvents"], [anchor])
            json.dumps(anchor)

    def test_mined_create_wrong_body_sender_nonce_or_type_rejected(self):
        faults = {"hash": ADMIN, "from": ACCOUNT, "to": TARGET, "nonce": "0x8", "chainId": "0x38",
                  "value": "0x1", "gas": "0x999", "gasPrice": "0xb", "input": "0x6001",
                  "blockHash": ADMIN, "blockNumber": "0xb", "transactionIndex": "0x1"}
        for key, value in faults.items():
            with self.subTest(key=key):
                values = self.fixture()
                values[3][key] = value
                with self.assertRaises(history.base.VerificationError): self.anchor(values)
        values = self.fixture()
        values[3]["from"] = None
        with self.assertRaises(history.base.VerificationError): self.anchor(values)

    def test_receipt_mismatch_failure_wrong_target_or_price_rejected(self):
        faults = {"transactionHash": ADMIN, "from": ACCOUNT, "to": TARGET, "contractAddress": ACCOUNT,
                  "status": "0x0", "blockHash": ADMIN, "blockNumber": "0xb", "transactionIndex": "0x1",
                  "gasUsed": "0xffffff", "effectiveGasPrice": "0x0"}
        for key, value in faults.items():
            with self.subTest(key=key):
                values = self.fixture()
                values[4][key] = value
                with self.assertRaises(history.base.VerificationError): self.anchor(values)

    def test_canonical_create_block_height_hash_membership_and_interval_rejected(self):
        for key, value in (("number", "0xb"), ("hash", ADMIN), ("transactions", [ADMIN]), ("transactions", [None])):
            values = self.fixture()
            values[5][key] = value
            with self.subTest(key=key), self.assertRaises(history.base.VerificationError): self.anchor(values)
        inputs, topics, row, _, _, _, rpc = self.fixture()
        with self.assertRaises(history.base.VerificationError):
            history.anchor_creation(rpc, "EscrowVault", row, inputs, topics, {TARGET: "EscrowVault"}, 11, 12, self.encoder)

    def test_constructor_missing_extra_changed_account_and_admin_order_rejected(self):
        for mode in ("missing", "extra", "account", "sender", "role", "admin-order"):
            values = self.fixture("ProtocolConfigRegistry")
            logs = values[4]["logs"]
            if mode == "missing": logs.pop()
            elif mode == "extra":
                other = copy.deepcopy(logs[0]); other["logIndex"] = "0x4"; logs.append(other)
            elif mode in ("account", "sender"):
                logs[0]["topics"][2 if mode == "account" else 3] = "0x" + "0" * 24 + ACCOUNT[2:]
            elif mode == "role": logs[0]["topics"][1] = ROLE
            else: logs[2]["topics"], logs[3]["topics"] = logs[3]["topics"], logs[2]["topics"]
            with self.subTest(mode=mode), self.assertRaises(history.base.VerificationError):
                self.anchor(values, "ProtocolConfigRegistry")

    def test_omitted_entire_constructor_range_logs_rejected(self):
        anchor = self.anchor(self.fixture())
        with self.assertRaises(history.base.VerificationError):
            history.require_creation_logs([], [anchor])
        duplicated = anchor["constructorEvents"] * 2
        with self.assertRaises(history.base.VerificationError):
            history.require_creation_logs(duplicated, [anchor])

    def test_precreation_event_and_constructor_identity_substitution_rejected(self):
        anchor = self.anchor(self.fixture())
        earlier = {**anchor["constructorEvents"][0], "blockNumber": 9, "transactionHash": ADMIN}
        with self.assertRaises(history.base.VerificationError):
            history.require_creation_logs([earlier, *anchor["constructorEvents"]], [anchor])
        changed = [{**anchor["constructorEvents"][0], "blockHash": ADMIN}]
        with self.assertRaises(history.base.VerificationError):
            history.require_creation_logs(changed, [anchor])

    def test_complete_runtime_mismatch_is_a_failed_check(self):
        rpc = mock.Mock(); rpc.get.return_value = "0x6001"
        checks = history.HistoryChecks(rpc, {"number": "0xa"}, mock.Mock(return_value=HASH))
        checks.code("EscrowVault", TARGET, expected_runtime=b"\x60\x00")
        row = next(item for item in checks.rows if item["check"].endswith("completeRuntimeMatches"))
        self.assertFalse(row["pass"])
        json.dumps(checks.rows)

    def test_creation_mode_pair_is_required_before_input_reads(self):
        with tempfile.TemporaryDirectory() as folder:
            args = ["--inputs", "fake-inputs.json", "--manifest", "fake-manifest.json",
                    "--output", str(Path(folder) / "new.json")]
            for option in ("--creation-report", "--creation-check"):
                with mock.patch.object(history.base, "sha256", side_effect=AssertionError("no input hash before pair gate")):
                    with self.assertRaisesRegex(history.base.VerificationError, "requires both"):
                        history.main([*args, option, "fake.json"])

    def test_failed_or_simulation_only_creation_evidence_rejected_before_constructor_use(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            report, check = root / "report.json", root / "check.json"
            report.write_text(json.dumps({"status": "SIMULATION_READY_FOR_REVIEW", "stage": "protocol"}))
            check.write_text(json.dumps({"status": "OFFLINE_COMPLETE_CREATE_INPUTS_PASS"}))
            with self.assertRaisesRegex(history.base.VerificationError, "Successful bound"):
                history.prepare_creation_evidence(report, check, root / "inputs.json", root / "manifest.json", {}, {}, self.encoder)

    def test_strict_batch_uses_bound_encoder_fixed_block_and_preserves_rows(self):
        rpc = mock.Mock()
        rpc.batch_calls.return_value = ["0x" + "0" * 63 + "1", ADMIN]
        encoder = mock.Mock(side_effect=["0x11111111", "0x22222222"])
        checks = history.BatchedHistoryChecks(rpc, {"number": "0xa"}, encoder, 25)
        with mock.patch.object(history.base, "cast", side_effect=AssertionError("unbound encoder")):
            checks.call("one", TARGET, "paused()", "bool", True)
            checks.equal("middle", 1, 1)
            checks.call("two", TARGET, "getRoleAdmin(bytes32)", "bytes32", ADMIN, ROLE)
            checks.flush()
        self.assertEqual([row["check"] for row in checks.rows], ["one", "middle", "two"])
        self.assertTrue(all(row["pass"] for row in checks.rows))
        self.assertEqual(rpc.batch_calls.call_args.args[0],
                         [({"to": TARGET, "data": "0x11111111"}, "0xa"), ({"to": TARGET, "data": "0x22222222"}, "0xa")])
        rpc.get.assert_not_called()

    def test_incomplete_batch_cannot_be_accepted(self):
        rpc = mock.Mock(); rpc.batch_calls.return_value = []
        checks = history.BatchedHistoryChecks(rpc, {"number": "0xa"}, mock.Mock(return_value="0x11111111"), 25)
        checks.call("one", TARGET, "paused()", "bool", True)
        with self.assertRaises(history.base.VerificationError): checks.flush()


if __name__ == "__main__":
    unittest.main()
