"""Local adversarial checks; no provider or encoder is invoked."""
import copy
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
                         {"eth_getLogs", "eth_getTransactionReceipt"})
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


if __name__ == "__main__":
    unittest.main()
