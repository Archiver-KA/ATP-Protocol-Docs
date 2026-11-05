"""Fail-closed evidence-parser checks; no compiler, solver or contract execution."""
import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('source_proof_worker', Path(__file__).with_name('source-proof-worker.py'))
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class EvidenceAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='atp-result-parser-', dir='/home/orina/.local/share/atp-halmos-v24/tmp')
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.raw = self.directory / 'raw.txt'
        self.raw.write_text('[PASS] check_A(uint256)\n')
        self.path = self.directory / 'result.json'
        self.config = {'harness': 'fixture.t.sol', 'contract': 'Fixture', 'expectedChecks': ['check_A'], 'scope': 'parser fixture only'}
        self.result = {'exitcode': 0, 'test_results': {'fixture.t.sol:Fixture': [{
            'name': 'check_A(uint256)', 'exitcode': 0, 'num_models': 0, 'models': [],
            'num_paths': [2, 1, 0], 'num_bounded_loops': 0}]}}

    def evaluate(self, result=None, exit_code=0):
        self.path.write_text(json.dumps(result if result is not None else self.result))
        return worker.validate_result(self.path, self.raw, self.config, exit_code)

    def test_complete_fixture_is_only_scoped(self):
        outcome = self.evaluate()
        self.assertEqual(outcome['status'], 'ASSERTION_CHECKS_PASS_NONVACUITY_PENDING')
        self.assertFalse(outcome['wholeProtocolProved'])
        self.assertFalse(outcome['deployedBytecodeProved'])

    def test_each_incomplete_signal_is_rejected(self):
        faults = [
            ('exitcode', 2), ('num_models', 1), ('models', [{}]),
            ('num_paths', [2, 0, 0]), ('num_paths', [2, 1, 1]),
            ('num_paths', None), ('num_bounded_loops', 1), ('num_bounded_loops', None),
        ]
        for field, value in faults:
            with self.subTest(field=field, value=value):
                result = copy.deepcopy(self.result)
                result['test_results']['fixture.t.sol:Fixture'][0][field] = value
                self.assertEqual(self.evaluate(result)['status'], 'INCOMPLETE_OR_FAILED')

    def test_missing_and_duplicate_checks_rejected(self):
        for rows in ([], self.result['test_results']['fixture.t.sol:Fixture'] * 2):
            result = copy.deepcopy(self.result)
            result['test_results']['fixture.t.sol:Fixture'] = rows
            self.assertEqual(self.evaluate(result)['status'], 'INCOMPLETE_OR_FAILED')

    def test_wrong_suite_rejected(self):
        result = copy.deepcopy(self.result)
        result['test_results']['other.t.sol:Other'] = result['test_results'].pop('fixture.t.sol:Fixture')
        self.assertEqual(self.evaluate(result)['status'], 'INCOMPLETE_OR_FAILED')

    def test_process_failure_overrides_passing_json(self):
        self.assertEqual(self.evaluate(exit_code=124)['status'], 'INCOMPLETE_OR_FAILED')

    def test_setup_warning_overrides_passing_json(self):
        for text in ('paths have not been fully explored due to the loop unrolling bound: 2',
                     'unsupported operation', 'solver result unknown', '[TIMEOUT]', 'Traceback'):
            with self.subTest(text=text):
                self.raw.write_text(text)
                self.assertEqual(self.evaluate()['status'], 'INCOMPLETE_OR_FAILED')

    def test_missing_json_cannot_pass(self):
        self.assertEqual(worker.validate_result(self.path, self.raw, self.config, 0)['status'], 'INCOMPLETE_OR_FAILED')


if __name__ == '__main__':
    unittest.main(verbosity=2)
