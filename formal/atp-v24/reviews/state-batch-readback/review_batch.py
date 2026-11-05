"""Local adversarial review of optional batched reads and full-bytecode stdin hashing."""
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
from Crypto.Hash import keccak as independent_keccak

ROOT = Path(__file__).resolve().parents[4]
HERE = ROOT / 'deployments/bsc-testnet-v24'
SPEC = importlib.util.spec_from_file_location('batch_author_tests', HERE / 'test_verify_deployment.py')
t = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(t)
v = t.v
TARGET = '0x' + '11' * 20


def rpc():
    instance = object.__new__(v.Rpc)
    instance._url, instance.calls = 'https://invalid.example.invalid', 0
    return instance


def response(payload):
    return io.BytesIO(json.dumps(payload).encode())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class IndependentControls(unittest.TestCase):
    def test_real_long_hash_matches_independent_keccak(self):
        for raw in (bytes(range(256)) * 96, b'\0' * 24480, b'\xff' * 24480):
            expected = independent_keccak.new(digest_bits=256, data=raw).hexdigest()
            self.assertEqual(v.cast('keccak', '0x' + raw.hex()), '0x' + expected)

    def test_id_offsets_and_reversed_responses_across_batches(self):
        instance, sent = rpc(), []
        instance.calls = 37

        def fake(request, **kwargs):
            rows = json.loads(request.data)
            sent.extend(rows)
            return response([{'jsonrpc': '2.0', 'id': row['id'], 'result': '0x' + v.word(row['id'])}
                             for row in reversed(rows)])

        calls = [({'to': TARGET, 'data': '0x12345678'}, '0x123')] * 2
        with patch.object(v.urllib.request, 'urlopen', side_effect=fake):
            self.assertEqual(instance.batch_calls(calls), ['0x' + v.word(i) for i in (38, 39)])
            self.assertEqual(instance.batch_calls(calls), ['0x' + v.word(i) for i in (40, 41)])
        self.assertEqual(instance.calls, 41)
        self.assertEqual([row['id'] for row in sent], [38, 39, 40, 41])
        self.assertTrue(all(row['method'] == 'eth_call' and row['params'][1] == '0x123' for row in sent))

    def test_stale_string_float_and_missing_ids_rejected(self):
        good = {'jsonrpc': '2.0', 'id': 38, 'result': '0x'}
        variants = [dict(good, id=1), dict(good, id='38'), dict(good, id=38.0),
                    {'jsonrpc': '2.0', 'result': '0x'}, dict(good, result='0xzz'),
                    dict(good, error=None), None, [good], {}]
        for row in variants:
            instance = rpc()
            instance.calls = 37
            with self.subTest(row=row), patch.object(v.urllib.request, 'urlopen', return_value=response([row])):
                with self.assertRaises(v.VerificationError):
                    instance.batch_calls([({'to': TARGET, 'data': '0x'}, '0x123')])

    def test_transport_failure_redacts_provider_details(self):
        secret = 'https://provider.invalid/private-credential'
        for error in (urllib.error.URLError(secret), OSError(secret), ValueError(secret)):
            with self.subTest(kind=type(error).__name__), patch.object(v.urllib.request, 'urlopen', side_effect=error):
                with self.assertRaises(v.VerificationError) as caught:
                    rpc().batch_calls([({'to': TARGET, 'data': '0x'}, '0x123')])
                self.assertNotIn(secret, str(caught.exception))

    def test_batched_rows_equal_sequential_rows_for_all_abi_kinds(self):
        data = ['0x' + f'{index:08x}' for index in range(1, 8)]
        string = '0x' + v.word(32) + v.word(3) + '415450' + '00' * 29
        reads = [('bool', True, '0x' + v.word(1)), ('uint', 7, '0x' + v.word(7)),
                 ('address', TARGET, '0x' + v.word(TARGET)), ('bytes32', '0x' + 'ab' * 32, '0x' + 'ab' * 32),
                 ('words', ['0x' + v.word(1), '0x' + v.word(2)], '0x' + v.word(1) + v.word(2)),
                 ('string', 'ATP', string), ('bool', True, '0x' + v.word(0))]
        encoded = {data[i]: item[2] for i, item in enumerate(reads)}

        class Fake:
            def __init__(self):
                self.blocks, self.sizes = [], []

            def get(self, method, params):
                if method != 'eth_call':
                    raise AssertionError('Unexpected method')
                self.blocks.append(params[1])
                return encoded[params[0]['data']]

            def batch_calls(self, calls):
                self.sizes.append(len(calls))
                self.blocks.extend(item[1] for item in calls)
                return [encoded[item[0]['data']] for item in calls]

        def populate(checks):
            for i, (kind, expected, _) in enumerate(reads):
                with patch.object(v, 'cast', return_value=data[i]):
                    checks.call(str(i), TARGET, 'unused()', kind, expected)
                checks.equal('local' + str(i), i, i)

        sequential = v.Checks(Fake(), {'number': '0x123'})
        populate(sequential)
        for size in (1, 2, 100):
            fake = Fake()
            batched = v.BatchedChecks(fake, {'number': '0x123'}, size)
            populate(batched)
            batched.flush()
            self.assertEqual(batched.rows, sequential.rows)
            self.assertEqual(fake.blocks, ['0x123'] * 7)
            self.assertEqual(sum(fake.sizes), 7)
            self.assertTrue(all(count <= size for count in fake.sizes))
            self.assertEqual(batched.pending, [])
            self.assertFalse(batched.rows[-2]['pass'])
            sizes = fake.sizes.copy()
            batched.flush()
            self.assertEqual(fake.sizes, sizes)

    def test_invalid_abi_from_success_response_cannot_pass(self):
        for raw, kind in (('0x', 'uint'), ('0x' + v.word(2), 'bool'),
                          ('0x' + v.word(2**160), 'address'),
                          ('0x' + v.word(32) + v.word(1) + 'ff' + '00' * 31, 'string')):
            fake = type('Fake', (), {'batch_calls': lambda self, calls: [raw]})()
            checks = v.BatchedChecks(fake, {'number': '0x123'}, 1)
            with patch.object(v, 'cast', return_value='0x12345678'):
                checks.call('invalid', TARGET, 'unused()', kind, 0)
            with self.subTest(kind=kind), self.assertRaises(v.VerificationError):
                checks.flush()
            self.assertEqual(checks.rows, [None])
            self.assertEqual(len(checks.pending), 1)

    def test_later_batch_failure_retains_unfinished_state(self):
        class Fake:
            def __init__(self):
                self.count = 0

            def batch_calls(self, calls):
                self.count += 1
                if self.count == 2:
                    raise v.VerificationError('fixture transport failure')
                return ['0x' + v.word(1)]

        checks = v.BatchedChecks(Fake(), {'number': '0x123'}, 1)
        with patch.object(v, 'cast', return_value='0x12345678'):
            checks.call('first', TARGET, 'unused()', 'uint', 1)
            checks.call('second', TARGET, 'unused()', 'uint', 1)
        with self.assertRaises(v.VerificationError):
            checks.flush()
        self.assertTrue(checks.rows[0]['pass'])
        self.assertIsNone(checks.rows[1])
        self.assertEqual(len(checks.pending), 2)

    def test_invalid_cli_batch_size_stops_before_input_read(self):
        for size in (-1, 101):
            with patch.object(v, 'load_json', side_effect=AssertionError('No input read')):
                with self.assertRaises(v.VerificationError):
                    v.main(['--inputs', 'unused.json', '--output', 'unused-output.json', '--batch-size', str(size)])


def main():
    encoder = Path(shutil.which('cast')).resolve()
    files = [HERE / 'verify_deployment.py', HERE / 'test_verify_deployment.py', Path(__file__),
             ROOT / 'formal/atp-v24/reviews/windows-bytecode-hash/before/verify_deployment.py',
             Path(independent_keccak.__file__), Path(sys.executable), encoder]
    files += list(Path(independent_keccak.__file__).parent.glob('_keccak*'))
    before = {str(path): sha(path) for path in files}
    log, commands = io.StringIO(), []
    original_popen, original_open = subprocess.Popen, io.open
    env = {key: value for key, value in os.environ.items() if key.upper() in
           {'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'TEMP', 'TMP', 'PROCESSOR_ARCHITECTURE'}}

    def guarded_popen(command, *args, **kwargs):
        if (not isinstance(command, (list, tuple)) or Path(command[0]).name.lower() not in ('cast', 'cast.exe')
                or len(command) < 2 or command[1] not in ('calldata', 'abi-encode', 'keccak')):
            raise AssertionError('Only pure local cast encoders allowed')
        commands.append({'operation': command[1], 'argvLength': sum(map(len, command)), 'stdin': kwargs.get('stdin') is not None})
        kwargs['env'] = env
        return original_popen([str(encoder), *command[1:]], *args, **kwargs)

    def guarded_open(file, *args, **kwargs):
        if isinstance(file, (str, bytes, Path)):
            value = str(file).replace('\\', '/').lower()
            if '/testnet-secrets/' in value or value.endswith('.env'):
                raise AssertionError('No secret-file access')
        return original_open(file, *args, **kwargs)

    suite = unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(t),
                               unittest.defaultTestLoader.loadTestsFromTestCase(IndependentControls)])
    with ExitStack() as stack:
        stack.enter_context(patch('urllib.request.urlopen', side_effect=AssertionError('No live RPC')))
        stack.enter_context(patch('socket.socket.connect', side_effect=AssertionError('No network')))
        stack.enter_context(patch('subprocess.Popen', side_effect=guarded_popen))
        stack.enter_context(patch('io.open', side_effect=guarded_open))
        stack.enter_context(patch('builtins.open', side_effect=guarded_open))
        with patch('sys.stdout', new_callable=io.StringIO):
            result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    after = {str(path): sha(path) for path in files}
    run = Path(__file__).parent / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run.mkdir(parents=True)
    (run / 'tests.txt').write_text(log.getvalue(), encoding='utf-8')
    output = {'schemaVersion': 1, 'status': 'PASS' if result.wasSuccessful() and before == after else 'FAIL',
              'authoredTests': 24, 'independentTests': 8, 'testsRun': result.testsRun,
              'bindingsBefore': before, 'bindingsAfter': after, 'unchanged': before == after,
              'localEncoderCalls': commands, 'testsSHA256': sha(run / 'tests.txt'),
              'scope': 'Local fake RPC/adversarial checks and real pure Keccak hashes only; no actual RPC, compiler, keys or signing.'}
    (run / 'result.json').write_text(json.dumps(output, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': output['status'], 'testsRun': result.testsRun,
                      'result': str((run / 'result.json').relative_to(ROOT)), 'sha256': sha(run / 'result.json')}))
    if not result.wasSuccessful():
        print(log.getvalue())
    return 0 if output['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
