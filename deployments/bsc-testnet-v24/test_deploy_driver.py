"""Boundary controls with local fakes only. No real secret, signer, RPC or Forge execution."""
import copy
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import deploy_driver as driver

KEY = '0x' + 'ab' * 32
URL = 'https://rpc.invalid/path/private-test-credential'


def plan(stage='helpers'):
    return {'stage': stage, 'target': driver.TARGETS[stage],
            'tools': {'forge': {'staged': 'pinned-forge.exe'}}}


def artifact(stage='helpers'):
    result = {'chain': 97, 'secretUntrustedField': KEY, 'transactions': []}
    names = ['BscTestnetAuthorityWallet'] * 3 if stage == 'helpers' else driver.CREATES
    for index, name in enumerate(names):
        result['transactions'].append({'transactionType': 'CREATE', 'contractName': name,
            'contractAddress': '0x' + f'{index + 1:040x}', 'arguments': [URL],
            'transaction': {'from': driver.BROADCASTER, 'to': None, 'gas': '0x186a0',
                            'gasPrice': '0xa', 'value': '0x0', 'input': '0x6000' + driver.OWNER[2:].zfill(64),
                            'nonce': hex(12 + index), 'chainId': '0x61'}})
    return result


class DriverBoundaries(unittest.TestCase):
    def test_default_mode_never_reads_credentials_or_executes(self):
        with patch.object(driver, 'prepare', return_value=Path('/fake/prepared')) as prepare, \
                patch.object(driver, 'credentials', side_effect=AssertionError('must not read')), \
                patch.object(driver, 'execute', side_effect=AssertionError('must not execute')), \
                patch('sys.stdout', new_callable=io.StringIO):
            self.assertEqual(driver.main(['--stage', 'helpers']), 0)
            prepare.assert_called_once_with('helpers', None)

    def test_no_resume_or_implicit_broadcast_flag(self):
        with patch('sys.stderr', new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                driver.main(['--stage', 'helpers', '--resume'])
        for broadcast in (False, True):
            command = driver.forge_command(plan(), Path('frozen-input'), 10, broadcast)
            self.assertEqual('--broadcast' in command, broadcast)
            self.assertIn('--slow', command)
            self.assertEqual(command[command.index('--rpc-url') + 1], 'bsc_testnet')
            for disallowed in ('--resume', '--skip-simulation', '--private-key', '--private-keys', '--ffi'):
                self.assertNotIn(disallowed, command)
            self.assertNotIn(KEY, command)
            self.assertNotIn(URL, command)

    def test_credentials_select_only_delegate_and_rpc(self):
        rows = io.StringIO('PRIVATE_KEY=do-not-select\nOTHER_KEY=ignore\n'
                           + f'SMOKE_AI_DELEGATE_PRIVATE_KEY="{KEY}"\nBSC_TESTNET_RPC_URL={URL}\n')
        self.assertEqual(driver.selected_credentials(rows), (KEY, URL))

    def test_duplicate_and_invalid_selected_credentials_fail_without_value(self):
        cases = [f'SMOKE_AI_DELEGATE_PRIVATE_KEY={KEY}\n' * 2 + f'BSC_TESTNET_RPC_URL={URL}\n',
                 f'SMOKE_AI_DELEGATE_PRIVATE_KEY=invalid\nBSC_TESTNET_RPC_URL={URL}\n',
                 f'SMOKE_AI_DELEGATE_PRIVATE_KEY={KEY}\nBSC_TESTNET_RPC_URL=file:///tmp/private\n']
        for value in cases:
            with self.assertRaises(driver.Stop) as caught:
                driver.selected_credentials(io.StringIO(value))
            self.assertNotIn(KEY, str(caught.exception))
            self.assertNotIn(URL, str(caught.exception))

    def test_environment_drops_credentials_and_foundry_overrides(self):
        additions = {'DEPLOYER_PRIVATE_KEY': KEY, 'BSC_TESTNET_RPC_URL': URL, 'ETH_RPC_URL': URL,
                     'FOUNDRY_FFI': 'true', 'FOUNDRY_CONFIG': 'unbound', 'AWS_SECRET_ACCESS_KEY': KEY}
        with patch.dict(os.environ, additions):
            selected = driver.child_environment()
            self.assertTrue(all(key not in selected for key in additions))
            self.assertEqual(os.environ['DEPLOYER_PRIVATE_KEY'], KEY)

    def test_export_guard_refuses_plain_and_encoded_runtime_credentials(self):
        for value in (KEY, KEY[2:], URL, URL.encode().hex()):
            with self.assertRaises(driver.Stop):
                driver.export_guard({'input': value}, KEY, URL)
        driver.export_guard({'broadcaster': driver.BROADCASTER, 'nonce': 12}, KEY, URL)

    def test_helper_projection_excludes_untrusted_artifact_fields(self):
        rows = driver.transactions(artifact(), plan(), 12, 10)
        self.assertEqual(len(rows), 3)
        self.assertNotIn(KEY, json.dumps(rows))
        self.assertNotIn(URL, json.dumps(rows))
        driver.export_guard(rows, KEY, URL)

    def test_helper_rejects_wrong_owner_chain_nonce_signer_gas_or_call(self):
        mutations = [lambda x: x.update(transactionType='CALL'),
                     lambda x: x['transaction'].update(input='0x6000' + '0' * 64),
                     lambda x: x['transaction'].update(chainId='0x38'),
                     lambda x: x['transaction'].update(nonce='0x13'),
                     lambda x: x['transaction'].update(**{'from': driver.OWNER}),
                     lambda x: x['transaction'].update(gas='0x0'),
                     lambda x: x['transaction'].update(gasPrice='0xb')]
        for mutation in mutations:
            sample = artifact()
            mutation(sample['transactions'][0])
            with self.assertRaises(driver.Stop):
                driver.transactions(sample, plan(), 12, 10)

    def test_protocol_requires_exact_fifteen_outer_creations(self):
        self.assertEqual(len(driver.transactions(artifact('protocol'), plan('protocol'), 12, 10)), 15)
        sample = artifact('protocol')
        sample['transactions'].pop()
        with self.assertRaises(driver.Stop):
            driver.transactions(sample, plan('protocol'), 12, 10)

    def test_secret_embedded_in_hex_transaction_is_not_publishable(self):
        sample = artifact()
        sample['transactions'][0]['transaction']['input'] = KEY + driver.OWNER[2:].zfill(64)
        rows = driver.transactions(sample, plan(), 12, 10)
        with self.assertRaises(driver.Stop):
            driver.export_guard(rows, KEY, URL)

    def test_review_rejects_nonce_source_gas_balance_and_failed_simulation(self):
        good = {'status': 'SIMULATION_READY_FOR_REVIEW', 'planSHA256': 'a' * 64,
                'preflight': {'nonce': 12, 'gasPriceWei': '10'},
                'transactions': driver.transactions(artifact(), plan(), 12, 10)}
        fresh = {'nonce': 12, 'gasPriceWei': '10', 'balanceWei': '3000000'}
        driver.review_gate(good, 'a' * 64, fresh)
        for changed in ({**fresh, 'nonce': 13}, {**fresh, 'gasPriceWei': '11'}, {**fresh, 'balanceWei': '1'}):
            with self.assertRaises(driver.Stop):
                driver.review_gate(good, 'a' * 64, changed)
        for changed in ({**good, 'status': 'FAILED'}, {**good, 'planSHA256': 'b' * 64}):
            with self.assertRaises(driver.Stop):
                driver.review_gate(changed, 'a' * 64, fresh)

    def test_transaction_body_ignores_only_hash(self):
        row = driver.transactions(artifact(), plan(), 12, 10)[0]
        self.assertEqual(driver.transaction_body([row]), driver.transaction_body([{**row, 'hash': '0x' + '1' * 64}]))
        self.assertNotEqual(driver.transaction_body([row]), driver.transaction_body([{**row, 'gasLimit': 2}]))

    def test_public_numeric_decoder_rejects_bool_negative_and_overflow(self):
        for value in (True, -1, 2**256, '0x' + '1' + '0' * 64, 'provider-private-message'):
            with self.assertRaises(driver.Stop):
                driver.uint(value)

    def test_read_rpc_cannot_send(self):
        with self.assertRaises(driver.base.VerificationError):
            driver.ReadRpc(URL).get('eth_sendRawTransaction', ['forbidden'])

    def test_path_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(driver.Stop):
                driver.contained(root / '../outside', root)

    def test_context_accepts_non_git_workspace_without_git_process(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.gitignore').write_text('.audit-tools/\n')
            (root / 'foundry.toml').write_text((driver.ROOT / 'foundry.toml').read_text())
            with patch.object(driver, 'ROOT', root), patch.object(driver, 'PRIVATE', root / '.audit-tools/private'), \
                    patch.object(driver.Path, 'home', return_value=root), patch.dict(os.environ, {'USERPROFILE': str(root)}), \
                    patch.object(driver.subprocess, 'run', side_effect=AssertionError('no git required')):
                driver.check_context()
                (root / '.gitignore').write_text('.audit-tools/\n!.audit-tools/unsafe\n')
                with self.assertRaises(driver.Stop):
                    driver.check_context()

    def test_prepared_public_input_path_accepts_only_top_level_public_json(self):
        self.assertIsNone(driver.prepared_inputs_path({'stage': 'helpers', 'publicInputsPath': None}))
        path = driver.HERE / 'public-inputs.json'
        self.assertEqual(driver.prepared_inputs_path({'stage': 'protocol',
            'publicInputsPath': path.relative_to(driver.ROOT).as_posix()}), path)

    def test_invalid_prepared_paths_rejected_before_any_repository_hash(self):
        prefix = driver.HERE.relative_to(driver.ROOT).as_posix()
        faults = [('helpers', prefix + '/public-inputs.json'), ('helpers', 0),
                  ('protocol', None), ('protocol', 0), ('protocol', {}),
                  ('protocol', '.audit-tools/testnet-secrets/legacy-test-wallets.env'),
                  ('protocol', prefix + '/../outside.json'),
                  ('protocol', prefix + '/nested/inputs.json'),
                  ('protocol', prefix + '/public-inputs.env'),
                  ('protocol', prefix + '/public-inputs:stream.json'),
                  ('protocol', str(driver.HERE / 'public-inputs.json')),
                  ('protocol', prefix.replace('/', '\\') + '\\public-inputs.json')]
        with tempfile.TemporaryDirectory() as folder:
            private = Path(folder)
            run = private / 'prepared'
            run.mkdir()
            for stage, path in faults:
                document = {'runId': run.name, 'stage': stage, 'target': driver.TARGETS[stage],
                            'chainId': 97, 'broadcaster': driver.BROADCASTER,
                            'owner': driver.OWNER, 'publicInputsPath': path}
                with self.subTest(stage=stage, path=path), \
                        patch.object(driver, 'PRIVATE', private), patch.object(driver, 'check_context'), \
                        patch.object(driver.base, 'load_json', return_value=document), \
                        patch.object(driver, 'repository_paths', side_effect=AssertionError('no repository read')), \
                        patch.object(driver, 'sha', side_effect=AssertionError('no hash read')):
                    with self.assertRaises(driver.Stop):
                        driver.validate_plan(run)

    def test_broadcast_missing_review_stops_before_credential_access(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'plan.json').write_text('{}')
            with patch.object(driver, 'PRIVATE', root), patch.object(driver, 'validate_plan', return_value=plan()), \
                    patch.object(driver, 'credentials', side_effect=AssertionError('must not read')):
                with self.assertRaises(driver.Stop):
                    driver.execute(root, 'broadcast', None, None)

    def test_persistent_cross_stage_guard_stops_before_credential_access(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'plan.json').write_text('{}')
            (root / 'active-broadcast.json').write_text('{}')
            with patch.object(driver, 'PRIVATE', root), patch.object(driver, 'validate_plan', return_value=plan()), \
                    patch.object(driver, 'credentials', side_effect=AssertionError('must not read')):
                with self.assertRaises(driver.Stop):
                    driver.execute(root, 'broadcast', None, None)

    def receipt_fixture(self, call=False):
        row = driver.transactions(artifact(), plan(), 12, 10)[0]
        row['hash'] = '0x' + '1' * 64
        if call:
            row.update(kind='CALL', to=row['address'])
        block_hash = '0x' + '2' * 64
        tx = {'hash': row['hash'], 'blockHash': block_hash, 'blockNumber': '0x64',
              'transactionIndex': '0x0', 'from': row['from'], 'to': row['to'],
              'nonce': '0xc', 'chainId': '0x61', 'value': '0x0', 'gasPrice': '0xa',
              'gas': hex(row['gasLimit']), 'input': row['input']}
        receipt = {'transactionHash': row['hash'], 'blockHash': block_hash, 'blockNumber': '0x64',
                   'transactionIndex': '0x0', 'from': row['from'], 'to': row['to'],
                   'status': '0x1', 'gasUsed': '0x100', 'effectiveGasPrice': '0xa',
                   'contractAddress': None if call else row['address']}
        block = {'hash': block_hash, 'number': '0x64', 'transactions': [row['hash']]}

        class FakeRpc:
            def get(self, method, params):
                return {'eth_getTransactionReceipt': receipt, 'eth_getTransactionByHash': tx,
                        'eth_getBlockByNumber': block, 'eth_chainId': '0x61'}[method]
        return row, tx, receipt, block, FakeRpc()

    def test_matching_finalized_receipt_and_transaction_accepted(self):
        for call in (False, True):
            row, _, _, _, rpc = self.receipt_fixture(call)
            result = driver.confirmed_receipts(rpc, [row], timeout=0)
            self.assertEqual(result[0]['transactionHash'], row['hash'])

    def test_inconsistent_mined_transaction_identity_rejected(self):
        faults = {'hash': '0x' + '3' * 64, 'blockHash': '0x' + '3' * 64,
                  'blockNumber': '0x65', 'transactionIndex': '0x1', 'from': driver.OWNER,
                  'to': driver.OWNER, 'nonce': '0xd', 'chainId': '0x38',
                  'gas': '0x123', 'gasPrice': '0xb', 'input': '0x1234', 'value': '0x1'}
        for field, value in faults.items():
            with self.subTest(field=field):
                row, tx, _, _, rpc = self.receipt_fixture()
                tx[field] = value
                with self.assertRaises(driver.Stop):
                    driver.confirmed_receipts(rpc, [row], timeout=0)

    def test_inconsistent_receipt_identity_and_economics_rejected(self):
        faults = {'transactionHash': '0x' + '3' * 64, 'blockHash': '0x' + '3' * 64,
                  'blockNumber': '0x65', 'transactionIndex': '0x1', 'from': driver.OWNER,
                  'to': driver.OWNER, 'status': '0x0', 'contractAddress': driver.OWNER,
                  'gasUsed': '0xfffffff', 'effectiveGasPrice': '0xb'}
        for field, value in faults.items():
            with self.subTest(field=field):
                row, _, receipt, _, rpc = self.receipt_fixture()
                receipt[field] = value
                with self.assertRaises(driver.Stop):
                    driver.confirmed_receipts(rpc, [row], timeout=0)
        row, _, receipt, _, rpc = self.receipt_fixture()
        receipt['effectiveGasPrice'] = '0x0'
        with self.assertRaises(driver.Stop):
            driver.confirmed_receipts(rpc, [row], timeout=0)
        row, _, receipt, _, rpc = self.receipt_fixture(call=True)
        receipt['contractAddress'] = driver.OWNER
        with self.assertRaises(driver.Stop):
            driver.confirmed_receipts(rpc, [row], timeout=0)

    def test_wrong_block_height_hash_or_membership_rejected(self):
        for field, value in [('number', '0x65'), ('hash', URL), ('transactions', ['0x' + '3' * 64])]:
            row, _, _, block, rpc = self.receipt_fixture()
            block[field] = value
            with self.assertRaises(driver.Stop):
                driver.confirmed_receipts(rpc, [row], timeout=0)

    def test_reorg_before_finality_acceptance_rejected(self):
        row, _, _, _, rpc = self.receipt_fixture()
        original = rpc.get
        height_reads = 0

        def changed(method, params):
            nonlocal height_reads
            result = original(method, params)
            if method == 'eth_getBlockByNumber' and params[0] == '0x64':
                height_reads += 1
                if height_reads > 1:
                    return {**result, 'hash': '0x' + '3' * 64}
            return result
        rpc.get = changed
        with self.assertRaises(driver.Stop):
            driver.confirmed_receipts(rpc, [row], timeout=0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
