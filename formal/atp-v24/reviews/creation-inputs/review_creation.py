"""Independent offline controls: no network, compiler, signing or secret-file access."""
from contextlib import ExitStack
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
HERE = ROOT / 'deployments/bsc-testnet-v24'
SPEC = importlib.util.spec_from_file_location('author_creation_tests', HERE / 'test_check_creation_inputs.py')
t = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(t)
c = t.c


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class IndependentControls(unittest.TestCase):
    def test_full_uint64_rlp_boundary_and_noninteger_nonce(self):
        self.assertEqual(c.create_rlp(t.BROADCASTER, 2**64 - 1).hex(),
                         'de94' + t.BROADCASTER[2:] + '88' + 'ff' * 8)
        for value in (1.0, '1', None, 2**64):
            with self.subTest(value=value), self.assertRaises(c.Error):
                c.create_rlp(t.BROADCASTER, value)

    def test_creation_ordinal_cannot_replace_transaction_nonce(self):
        report = t.fixture('protocol')
        ordinal = 12
        for row in report['transactions']:
            if row['kind'] == 'CREATE':
                row['address'] = t.fixture_address(t.BROADCASTER, ordinal)
                ordinal += 1
        with self.assertRaises(c.Error):
            c.check_transactions(report, t.BROADCASTER, inputs=t.public_inputs(), address_fn=t.fixture_address)

    def test_internal_nonce_zero_is_rejected_by_manifest(self):
        report = t.fixture('protocol')
        _, modules, _ = c.check_transactions(report, t.BROADCASTER, inputs=t.public_inputs(),
                                            address_fn=t.fixture_address)
        modules['SessionExecutor'] = t.fixture_address(modules['SessionExecutorFactory'], 0)
        with self.assertRaises(c.Error):
            c.check_transactions(report, t.BROADCASTER, inputs=t.public_inputs(),
                                 manifest={'modules': modules}, address_fn=t.fixture_address)

    def protocol_fixture(self):
        report, inputs = t.fixture('protocol'), t.public_inputs()
        _, modules, _ = c.check_transactions(report, t.BROADCASTER, inputs=inputs, address_fn=t.fixture_address)
        artifacts, records = {}, {}
        for name in [*c.ORDER, 'SessionExecutor', c.r.HELPER_CONTRACT]:
            types, values = c.constructor_spec(name, inputs, modules, t.BROADCASTER, t.OWNER)
            artifact = {'abi': [{'type': 'constructor', 'stateMutability': 'nonpayable',
                                'inputs': [{'type': kind} for kind in types]}],
                        'bytecode': {'object': '0x60006000'}}
            artifacts[name + '.json'] = artifact
            records[name] = {'artifact': name + '.json', 'artifactSHA256': 'a' * 64,
                             'buildInfo': 'build.json', 'buildInfoSHA256': 'a' * 64}
            for row in report['transactions']:
                if row['kind'] == 'CREATE' and row['contract'] == name:
                    row['input'] = '0x' + c.initcode(artifact, types, values).hex()
        bundle = {'schemaVersion': 1, 'helper': records[c.r.HELPER_CONTRACT],
                  'modules': {name: records[name] for name in c.v.MODULES}}
        return report, inputs, artifacts, bundle

    def verify_fixture(self, report, inputs, artifacts, bundle):
        script = (c.r.ROOT / c.SCRIPT_PINS['protocol'][0]).resolve()
        factory = (c.r.ROOT / c.r.MODULE_SOURCES['SessionExecutorFactory']).resolve()

        def sha(path):
            path = Path(path).resolve()
            return c.SCRIPT_PINS['protocol'][1] if path == script else c.FACTORY_PIN if path == factory else 'a' * 64

        def fake_keccak(operation, value):
            self.assertEqual(operation, 'keccak')
            return '0x' + hashlib.sha256(bytes.fromhex(value[2:])).hexdigest()

        with patch.object(c.v, 'sha256', side_effect=sha), \
                patch.object(c.v, 'cast', side_effect=fake_keccak), \
                patch.object(c.r, 'load_artifact', return_value=(b'', {}, {}, {})), \
                patch.object(c.r, 'artifact_path', side_effect=lambda base, name: Path('/fixture') / name), \
                patch.object(c.v, 'load_json', side_effect=lambda path: artifacts[path.name]):
            return c.verify(report, bundle, Path('/fixture'), t.BROADCASTER, inputs=inputs)

    def test_protocol15_complete_flow_and_internal_claim(self):
        report, inputs, artifacts, bundle = self.protocol_fixture()
        result = self.verify_fixture(report, inputs, artifacts, bundle)
        self.assertEqual(len(result['outerCreates']), 15)
        self.assertEqual(len(result['modules']), 16)
        self.assertEqual(result['internalCreation']['claim'], 'ADDRESS_FORMULA_ONLY_NO_INTERNAL_TRACE')
        self.assertNotIn('receipts', result)

    def test_each_protocol_creation_rejects_changed_argument_or_opcode_and_suffix(self):
        report, inputs, artifacts, bundle = self.protocol_fixture()
        for index, row in enumerate(report['transactions']):
            if row['kind'] != 'CREATE':
                continue
            raw = bytes.fromhex(row['input'][2:])
            changed = raw[:-1] + bytes([raw[-1] ^ 1])
            for data in (changed, raw + b'\0', raw[:-1]):
                candidate = copy.deepcopy(report)
                candidate['transactions'][index]['input'] = '0x' + data.hex()
                with self.subTest(contract=row['contract'], length=len(data)), self.assertRaises(c.Error):
                    self.verify_fixture(candidate, inputs, artifacts, bundle)

    def test_changed_constructor_width_and_internal_empty_bytecode_rejected(self):
        for name, kind in [('SIN', 'width'), ('SessionExecutor', 'empty')]:
            report, inputs, artifacts, bundle = self.protocol_fixture()
            if kind == 'width':
                artifacts[name + '.json']['abi'][0]['inputs'][1]['type'] = 'uint128'
            else:
                artifacts[name + '.json']['bytecode']['object'] = '0x'
            with self.subTest(name=name), self.assertRaises(c.Error):
                self.verify_fixture(report, inputs, artifacts, bundle)


def main():
    bound = [HERE / name for name in ('check_creation_inputs.py', 'test_check_creation_inputs.py',
             'CREATION_INPUT_LINKAGE.md', 'verify_runtime_linkage.py', 'verify_deployment.py')]
    bound += [ROOT / c.SCRIPT_PINS[stage][0] for stage in ('helpers', 'protocol')]
    bound += [ROOT / source for source in c.r.MODULE_SOURCES.values()]
    bound += [ROOT / c.r.HELPER_SOURCE, Path(__file__)]
    before = {str(path.relative_to(ROOT)): file_sha(path) for path in bound}
    log = io.StringIO()
    original_popen = subprocess.Popen
    original_open = io.open
    calls = []

    def guarded_open(file, *args, **kwargs):
        if isinstance(file, (str, bytes, Path)):
            name = str(file).replace('\\', '/').lower()
            if '/testnet-secrets/' in name or name.endswith('.env'):
                raise AssertionError('Secret-file access forbidden in offline review')
        return original_open(file, *args, **kwargs)

    def guarded_popen(command, *args, **kwargs):
        if (not isinstance(command, (list, tuple)) or Path(command[0]).name.lower() not in ('cast.exe', 'cast')
                or not (list(command[1:]) == ['--version']
                        or (len(command) == 3 and command[1] == 'keccak' and command[2].startswith('0x')))):
            raise AssertionError('Only local cast version/hex Keccak allowed in offline review')
        calls.append(list(command))
        return original_popen(command, *args, **kwargs)

    suite = unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(t),
                               unittest.defaultTestLoader.loadTestsFromTestCase(IndependentControls)])
    with ExitStack() as stack:
        stack.enter_context(patch('io.open', side_effect=guarded_open))
        stack.enter_context(patch('builtins.open', side_effect=guarded_open))
        stack.enter_context(patch('subprocess.Popen', side_effect=guarded_popen))
        stack.enter_context(patch('urllib.request.urlopen', side_effect=AssertionError('No RPC/network')))
        stack.enter_context(patch('socket.socket.connect', side_effect=AssertionError('No network')))
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    after = {str(path.relative_to(ROOT)): file_sha(path) for path in bound}
    run = Path(__file__).parent / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run.mkdir(parents=True)
    (run / 'tests.txt').write_text(log.getvalue(), encoding='utf-8')
    output = {'schemaVersion': 1, 'status': 'PASS' if result.wasSuccessful() and before == after else 'FAIL',
              'authoredTests': 11, 'independentTests': 6, 'testsRun': result.testsRun,
              'before': before, 'after': after, 'unchanged': before == after,
              'subprocessLimit': 'Local cast --version and keccak of public hex only',
              'subprocessCalls': calls, 'testsSHA256': file_sha(run / 'tests.txt'),
              'limits': ['Fake protocol artifacts/Keccak test acceptance logic, not compiler or EVM execution.',
                         'Real helper regression reads already existing public simulation/compiler artifacts.',
                         'No independent chain evidence, CALL correctness or internal CREATE trace established.']}
    (run / 'result.json').write_text(json.dumps(output, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': output['status'], 'testsRun': result.testsRun,
                      'run': str(run.relative_to(ROOT)), 'resultSHA256': file_sha(run / 'result.json')}))
    if not result.wasSuccessful():
        print(log.getvalue())
    return 0 if output['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
