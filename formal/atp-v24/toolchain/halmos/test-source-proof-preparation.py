"""Lightweight exact-selection and empty-cache guards; no compiler, EVM or solver."""
import importlib.util
import re
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


runner = module('runner', 'source-proof-runner.py')
worker = module('worker', 'source-proof-worker.py')


class PreparationGuards(unittest.TestCase):
    def test_exact_original_name_has_no_prefix_or_suffix_match(self):
        source = '\n'.join(f'function check_X{i}(uint256 x) public {{}}' for i in range(12)).encode()
        declared, selected, pattern = runner.select_checks(source, 'vault', ['check_X1'])
        self.assertEqual(len(declared), 12)
        self.assertEqual(selected, ['check_X1'])
        self.assertTrue(re.search(pattern, 'check_X1(uint256)'))
        for other in ('check_X10(uint256)', 'prefix_check_X1(uint256)', 'check_X1Extra(uint256)'):
            self.assertIsNone(re.search(pattern, other))

    def test_unknown_duplicate_or_overloaded_name_cannot_be_selected(self):
        source = '\n'.join(f'function check_X{i}() public {{}}' for i in range(12)).encode()
        for requested in (['check_Missing'], ['check_X1', 'check_X1']):
            with self.assertRaises(RuntimeError):
                runner.select_checks(source, 'vault', requested)
        with self.assertRaises(RuntimeError):
            runner.select_checks(source + b'\nfunction check_X1(uint256) public {}', 'vault', None)

    def test_original_lane_count_remains_enforced_for_subset(self):
        with self.assertRaises(RuntimeError):
            runner.select_checks(b'function check_X1() public {}', 'vault', ['check_X1'])

    def test_cache_must_exist_and_remain_empty(self):
        with tempfile.TemporaryDirectory(dir='/home/orina/.local/share/atp-halmos-v24/tmp') as value:
            path = Path(value)
            self.assertTrue(worker.empty_cache_prefix(path)['empty'])
            (path / 'fixture.pyc').write_bytes(b'untrusted cache')
            with self.assertRaises(RuntimeError):
                worker.empty_cache_prefix(path)
            with self.assertRaises(RuntimeError):
                worker.empty_cache_prefix(path / 'missing')

    def test_cache_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory(dir='/home/orina/.local/share/atp-halmos-v24/tmp') as value:
            path = Path(value)
            target = path / 'target'
            target.mkdir()
            link = path / 'link'
            link.symlink_to(target, target_is_directory=True)
            with self.assertRaises(RuntimeError):
                worker.empty_cache_prefix(link)


if __name__ == '__main__':
    unittest.main(verbosity=2)
