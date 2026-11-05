"""Observer unit fixtures only: no EVM, compiler or real SMT solver is executed."""
import importlib.util
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

spec = importlib.util.spec_from_file_location('source_observer', Path(__file__).with_name('source-proof-observer.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Calldata:
    def __getitem__(self, key):
        return NS(unwrap=lambda: bytes.fromhex('cafefeed'))


class ObserverChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir='/home/orina/.local/share/atp-halmos-v24/tmp')
        self.addCleanup(self.temp.cleanup)
        self.observer = module.EndpointObserver(Path(self.temp.name), Path('/unused/fake-z3'), 1, 128,
                                                threading.Lock(), lambda context: False, lambda query: query)
        self.ctx = NS(info=NS(sig='check_X(uint256)', name='check_X', contract_name='Fixture', selector='cafefeed'),
                      args=NS(panic_error_codes=set(), cache_solver=False, test_parallel=False, solver_threads=1),
                      max_call_depth=0)
        self.message = NS(fun_info=self.ctx.info, call_scheme=0xf1, target=1234, data=Calldata())
        self.ex = NS(context=NS(message=self.message, depth=1, output=NS(error=None, return_scheme=0xf3, data=b''),
                                is_stuck=lambda: False), callback=None, is_panic_of=lambda codes: False,
                     path=NS(conditions={}, to_smt2=lambda args: NS(smtlib='(set-logic QF_BV)', assertions=[])))
        self.calls = []

        def query(directory, stem, smt, with_model=False):
            self.calls.append((stem, smt, with_model))
            return {'status': 'SAT', 'exitCode': 0, 'withModel': with_model, 'artifacts': {}}
        self.observer.query = query

    def observe(self):
        self.observer.observe(self.ctx, self.ex, 0, self.message)

    def test_top_level_normal_queries_model_without_state_mutation(self):
        original_message = self.ex.context.message
        self.observe()
        row = self.observer.rows[self.ctx.info.sig]
        self.assertTrue(row['satWitness'])
        self.assertEqual(row['endpointCounts']['normalCandidates'], 1)
        self.assertEqual([call[2] for call in self.calls], [False, True])
        self.assertIs(self.ex.context.message, original_message)
        self.assertEqual(self.ex.path.conditions, {})

    def test_nested_call_cannot_be_witness(self):
        self.ex.context.depth = 2
        with self.assertRaises(RuntimeError):
            self.observe()
        self.assertEqual(self.calls, [])

    def test_callback_cannot_be_witness(self):
        self.ex.callback = object()
        with self.assertRaises(RuntimeError):
            self.observe()

    def test_setup_cannot_be_witness(self):
        self.ctx.info.sig = 'setUp()'
        with self.assertRaises(RuntimeError):
            self.observe()

    def test_panic_and_stuck_are_not_normal(self):
        self.ex.is_panic_of = lambda codes: True
        self.observe()
        self.ex.is_panic_of = lambda codes: False
        self.ex.context.is_stuck = lambda: True
        self.observe()
        counts = self.observer.rows[self.ctx.info.sig]['endpointCounts']
        self.assertEqual(counts['panicOrGlobalFailCandidates'], 1)
        self.assertEqual(counts['stuckCandidates'], 1)
        self.assertEqual(counts['normalCandidates'], 0)
        self.assertEqual(self.calls, [])

    def test_unsat_is_not_witness(self):
        self.observer.query = lambda *args, **kwargs: {'status': 'UNSAT', 'exitCode': 0, 'artifacts': {}}
        self.observe()
        self.assertFalse(self.observer.rows[self.ctx.info.sig]['satWitness'])

    def test_error_and_unknown_cannot_parse_as_sat(self):
        for output, code in [('unknown\n', 0), ('sat\n(error "bad")\n', 0), ('sat\n', 1), ('timeout\n', 0)]:
            self.assertNotEqual(module.result_kind(output, code), 'SAT')


if __name__ == '__main__':
    unittest.main(verbosity=2)
