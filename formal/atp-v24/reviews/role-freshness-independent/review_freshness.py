"""Independent local review: fake RPC, real retained public artifacts, no external calls."""
from contextlib import ExitStack
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from Crypto.Hash import keccak

ROOT = Path(__file__).resolve().parents[4]
HERE = ROOT / 'deployments/bsc-testnet-v24'
sys.path.insert(0, str(HERE))
import test_verify_role_history as t
h = t.history


def pure_encoder(operation, value):
    if operation != 'keccak':
        raise AssertionError('Only local Python Keccak permitted')
    raw = bytes.fromhex(value[2:]) if value.startswith('0x') else value.encode()
    return '0x' + keccak.new(digest_bits=256, data=raw).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class BindingControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = HERE / 'driver-evidence/20260920T151041333658Z-broadcast-protocol.json'
        cls.check = HERE / 'protocol-creation-check-20260920.json'
        cls.inputs_path, cls.manifest_path = HERE / 'public-inputs.json', HERE / 'deployment-manifest.json'
        cls.inputs = h.base.validate_inputs(h.base.load_json(cls.inputs_path))
        cls.manifest = h.base.validate_manifest(h.base.load_json(cls.manifest_path))
        cls.prepared = cls.prepare(cls.check)

    @classmethod
    def prepare(cls, check):
        return h.prepare_creation_evidence(cls.report, check, cls.inputs_path, cls.manifest_path,
                                           cls.inputs, cls.manifest, pure_encoder)

    def test_actual_public_evidence_binds_all_six_complete_runtimes(self):
        expected = {'ProtocolConfigRegistry', 'SettlementFeePolicy', 'EscrowVault',
                    'AssetRegistry', 'DelegationManager', 'SettlementEngine'}
        self.assertEqual(set(self.prepared['transactions']), expected)
        self.assertEqual(set(self.prepared['expectedRuntimes']), expected)
        self.assertTrue(all(len(raw) > 1000 for raw in self.prepared['expectedRuntimes'].values()))
        self.assertTrue(all(sha(Path(path)) == digest for path, digest in self.prepared['bindings'].items()))

    def test_forged_pass_contents_rejected_by_recomputation(self):
        document = h.base.load_json(self.check)
        document['outerCreates'][0]['completeInputSHA256'] = '0' * 64
        with tempfile.TemporaryDirectory() as folder:
            candidate = Path(folder) / 'forged-check.json'
            candidate.write_text(json.dumps(document), encoding='utf-8')
            with self.assertRaisesRegex(h.base.VerificationError, 'differs from local'):
                self.prepare(candidate)

    def test_public_binding_and_constructor_source_pin_drift_fail_closed(self):
        document = h.base.load_json(self.check)
        for field in ('inputToolBindingsBefore', 'inputToolBindingsAfter'):
            document[field][str(self.manifest_path.resolve())] = '0' * 64
        with tempfile.TemporaryDirectory() as folder:
            candidate = Path(folder) / 'unbound-check.json'
            candidate.write_text(json.dumps(document), encoding='utf-8')
            with self.assertRaisesRegex(h.base.VerificationError, 'does not bind'):
                self.prepare(candidate)
        name = next(iter(h.CREATION_SOURCE_PINS))
        with patch.dict(h.CREATION_SOURCE_PINS, {name: '0' * 64}):
            with self.assertRaisesRegex(h.base.VerificationError, 'constructor/event source changed'):
                self.prepare(self.check)


class ExtraAnchorControls(unittest.TestCase):
    def setUp(self):
        self.author = t.CreationFreshnessTests()

    def test_constructor_semantics_independent_of_generated_fixture(self):
        inputs = {'EXPECTED_DEPLOYER': t.SENDER, 'ATP_PAUSER': t.ACCOUNT}
        expected = {
            'ProtocolConfigRegistry': [('grant', 'DEFAULT_ADMIN_ROLE', t.SENDER),
                ('grant', 'GOVERNANCE_ROLE', t.SENDER), ('grant', 'PAUSER_ROLE', t.SENDER),
                ('admin', 'PAUSER_ROLE', 'GOVERNANCE_ROLE')],
            'SettlementFeePolicy': [('grant', 'DEFAULT_ADMIN_ROLE', t.SENDER),
                ('grant', 'POLICY_ADMIN_ROLE', t.SENDER), ('grant', 'TOKEN_GUARDIAN_ROLE', t.ACCOUNT)],
            'EscrowVault': [('grant', 'DEFAULT_ADMIN_ROLE', t.SENDER)],
            'AssetRegistry': [('grant', 'DEFAULT_ADMIN_ROLE', t.SENDER), ('grant', 'ISSUER_ROLE', t.SENDER)],
            'DelegationManager': [('grant', 'DEFAULT_ADMIN_ROLE', t.SENDER)],
            'SettlementEngine': [('grant', 'DEFAULT_ADMIN_ROLE', t.SENDER)]}
        role = lambda name: h.base.ZERO_HASH if name == 'DEFAULT_ADMIN_ROLE' else pure_encoder('keccak', name)
        for name, rows in expected.items():
            actual = h.constructor_role_events(name, inputs, pure_encoder)
            wanted = []
            for kind, role_name, account in rows:
                if kind == 'grant':
                    wanted.append({'kind': kind, 'role': role(role_name), 'account': account, 'sender': t.SENDER})
                else:
                    wanted.append({'kind': kind, 'role': role(role_name), 'previousAdmin': h.base.ZERO_HASH,
                                   'newAdmin': role(account)})
            self.assertEqual(actual, wanted, name)

    def test_cross_module_constructor_emission_rejected(self):
        values = self.author.fixture()
        added = copy.deepcopy(values[4]['logs'][0])
        added.update(address=t.ACCOUNT, logIndex='0x1')
        values[4]['logs'].append(added)
        inputs, topics, row, _, _, _, rpc = values
        with self.assertRaisesRegex(h.base.VerificationError, 'cross-module'):
            h.anchor_creation(rpc, 'EscrowVault', row, inputs, topics,
                              {t.TARGET: 'EscrowVault', t.ACCOUNT: 'AssetRegistry'}, 9, 12, self.author.encoder)

    def test_same_block_earlier_transaction_cannot_precede_create(self):
        values = self.author.fixture()
        values[3]['transactionIndex'] = values[4]['transactionIndex'] = '0x2'
        values[4]['logs'][0]['transactionIndex'] = '0x2'
        values[5]['transactions'] = [t.ADMIN, t.ROLE, t.TX]
        anchor = self.author.anchor(values)
        earlier = {**anchor['constructorEvents'][0], 'transactionIndex': 1,
                   'transactionHash': t.ADMIN, 'logIndex': 0}
        with self.assertRaisesRegex(h.base.VerificationError, 'precedes'):
            h.require_creation_logs([earlier, *anchor['constructorEvents']], [anchor])

    def run_main_fixture(self, reorg=False):
        inputs, topics, row, tx, receipt, block, _ = self.author.fixture()
        modules = {'AtomCore': t.ACCOUNT, 'EscrowVault': t.TARGET}
        manifest = {'modules': modules, 'deploymentFromBlock': 9, 'deploymentToBlock': 12}
        calls, batch_calls = [], []

        class Encoder:
            before = {'fixture': 'bound-local'}

            def __call__(self, operation, value, *args):
                if operation == 'keccak':
                    return self_author.encoder(operation, value)
                return {'paused()': '0x11111111', 'getRoleAdmin(bytes32)': '0x22222222',
                        'hasRole(bytes32,address)': '0x33333333'}[value]

            def binding(self):
                return self.before

        self_author = self.author

        class Rpc:
            def __init__(self):
                self.calls = 0

            def get(self, method, params):
                self.calls += 1
                calls.append((method, params))
                if method == 'eth_chainId':
                    return '0x61'
                if method == 'eth_getBlockByNumber':
                    if params[0] == '0xa':
                        return block
                    return {'number': '0xc', 'hash': t.ADMIN if reorg and params[0] == '0xc' else t.HASH,
                            'timestamp': '0x123'}
                if method == 'eth_getCode':
                    if params != [t.TARGET, '0xc']:
                        raise AssertionError('Historical code absence must not be queried')
                    return '0x6000'
                if method == 'eth_getTransactionByHash':
                    return tx
                if method == 'eth_getTransactionReceipt':
                    return receipt
                if method == 'eth_getLogs':
                    return receipt['logs']
                raise AssertionError('Unexpected RPC fixture method')

            def batch_calls(self, values):
                self.calls += len(values)
                batch_calls.extend(values)
                return [h.base.ZERO_HASH if value[0]['data'] == '0x22222222' else '0x' + h.base.word(1)
                        for value in values]

        creation = {'transactions': {'EscrowVault': row}, 'expectedRuntimes': {'EscrowVault': b'\x60\0'},
                    'bindings': {}, 'creationReportSHA256': 'a' * 64, 'creationCheckSHA256': 'b' * 64}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ip, mp, op = root / 'inputs.json', root / 'manifest.json', root / 'result.json'
            ip.write_text('{}'); mp.write_text('{}')
            with patch.object(h.base, 'validate_inputs', return_value=inputs), \
                    patch.object(h.base, 'validate_manifest', return_value=manifest), \
                    patch.object(h, 'expected_roles', return_value={'EscrowVault': {'DEFAULT_ADMIN_ROLE': [t.SENDER]}}), \
                    patch.object(h, 'BoundCast', Encoder), patch.object(h, 'HistoryRpc', Rpc), \
                    patch.object(h, 'prepare_creation_evidence', return_value=creation), \
                    patch('sys.stdout', new_callable=io.StringIO):
                code = h.main(['--inputs', str(ip), '--manifest', str(mp), '--output', str(op),
                               '--creation-report', 'fixture-report.json', '--creation-check', 'fixture-check.json',
                               '--batch-size', '2'])
            output = json.loads(op.read_text(encoding='utf-8'))
        self.assertTrue(all(value[1] == '0xc' for value in batch_calls))
        self.assertEqual(output['freshnessEvidenceMode'], 'CANONICAL_OUTER_CREATE_AND_CONSTRUCTOR_LOGS')
        self.assertFalse(output['historicalCodeAbsenceChecked'])
        self.assertFalse(any('.absentBeforeDeployment' in value['check'] for value in output['checks']))
        return code, output

    def test_main_creation_mode_never_invents_historical_absence(self):
        code, output = self.run_main_fixture()
        self.assertEqual(code, 0)
        self.assertEqual(output['status'], 'PASS_WITHIN_STATED_SCOPE')
        self.assertEqual(output['ethCallBatchSize'], 2)

    def test_main_reorg_after_batch_yields_failed_report(self):
        code, output = self.run_main_fixture(reorg=True)
        self.assertEqual(code, 1)
        self.assertEqual(output['status'], 'FAIL')
        self.assertFalse(next(row for row in output['checks'] if row['check'] == 'pinnedBlockStillCanonical')['pass'])


def main():
    files = [HERE / name for name in ('verify_role_history.py', 'test_verify_role_history.py',
             'verify_deployment.py', 'check_creation_inputs.py', 'verify_runtime_linkage.py')]
    files += [ROOT / name for name in h.CREATION_SOURCE_PINS]
    files += [Path(__file__), Path(sys.executable), Path(keccak.__file__)]
    files += list(Path(keccak.__file__).parent.glob('_keccak*'))
    before = {str(path): sha(path) for path in files}
    log = io.StringIO()
    original_open = io.open

    def guarded_open(file, *args, **kwargs):
        if isinstance(file, (str, bytes, Path)):
            value = str(file).replace('\\', '/').lower()
            if '/testnet-secrets/' in value or value.endswith('.env'):
                raise AssertionError('Secret-file read forbidden')
        return original_open(file, *args, **kwargs)

    suite = unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(t),
                               unittest.defaultTestLoader.loadTestsFromTestCase(BindingControls),
                               unittest.defaultTestLoader.loadTestsFromTestCase(ExtraAnchorControls)])
    with ExitStack() as stack:
        stack.enter_context(patch('urllib.request.urlopen', side_effect=AssertionError('No live RPC')))
        stack.enter_context(patch('socket.socket.connect', side_effect=AssertionError('No network')))
        stack.enter_context(patch('subprocess.Popen', side_effect=AssertionError('No subprocess')))
        stack.enter_context(patch('io.open', side_effect=guarded_open))
        stack.enter_context(patch('builtins.open', side_effect=guarded_open))
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    after = {str(path): sha(path) for path in files}
    run = Path(__file__).parent / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run.mkdir(parents=True)
    (run / 'tests.txt').write_text(log.getvalue(), encoding='utf-8')
    prepared = getattr(BindingControls, 'prepared', {})
    evidence = {'schemaVersion': 1, 'status': 'PASS' if result.wasSuccessful() and before == after else 'FAIL',
                'authoredTests': 37, 'independentTests': 8, 'testsRun': result.testsRun,
                'bindingsBefore': before, 'bindingsAfter': after, 'unchanged': before == after,
                'actualPublicCreationBindings': prepared.get('bindings'),
                'actualSixRuntimeSizes': {key: len(raw) for key, raw in prepared.get('expectedRuntimes', {}).items()},
                'testsSHA256': sha(run / 'tests.txt'),
                'scope': 'Offline fakes and retained public compiler evidence. Main plumbing fixture reduces role/module count; six-module validation is separately checked against actual public evidence. No actual RPC, process execution, signing or compiler.'}
    (run / 'result.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': evidence['status'], 'testsRun': result.testsRun,
                      'result': str((run / 'result.json').relative_to(ROOT)), 'sha256': sha(run / 'result.json')}))
    if not result.wasSuccessful():
        print(log.getvalue())
    return 0 if evidence['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
