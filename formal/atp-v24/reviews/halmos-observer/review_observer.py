"""Independent lightweight observer review controls. No compile/proof/solver process.

Uses installed pinned Halmos serialization/refinement and synthetic endpoints.
Every SAT/UNSAT string in acceptance fixtures is explicitly synthetic.
"""
from __future__ import annotations
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import threading
from types import SimpleNamespace as NS
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TOOL = ROOT / 'formal/atp-v24/toolchain/halmos'
FILES = ['source-proof-observer.py', 'source-proof-worker.py', 'source-proof-runner.py', 'source-proof-entry.sh']


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    import halmos
    import halmos.sevm as sevm
    import halmos.solve as solve
    from halmos.bytevec import ByteVec
    from eth_hash.auto import keccak
    import z3
    from datetime import datetime, timezone

    folder = HERE / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    snapshots = folder / 'snapshots'
    snapshots.mkdir()
    before = {}
    for name in FILES:
        raw = (TOOL / name).read_bytes()
        before[str((TOOL / name).relative_to(ROOT))] = sha(raw)
        (snapshots / name).write_bytes(raw)
    observer_mod = load(snapshots / FILES[0], 'reviewed_observer')
    worker = load(snapshots / FILES[1], 'reviewed_worker')
    package = Path(halmos.__file__).parent
    pins = {}
    for name, pin in observer_mod.PINNED_MODULES.items():
        raw = (package / name).read_bytes()
        if sha(raw) != pin:
            raise RuntimeError('Installed Halmos module mismatch: ' + name)
        pins[name] = {'path': str(package / name), 'sha256': pin}
        (snapshots / ('halmos-' + name)).write_bytes(raw)

    class Controls(unittest.TestCase):
        def setUp(self):
            self.directory = folder / self._testMethodName
            self.directory.mkdir()
            self.signature = 'check_fixture(uint256)'
            self.selector = keccak(self.signature.encode())[:4]
            info = NS(sig=self.signature, selector=self.selector.hex(), contract_name='Fixture', name='check_fixture')
            self.message = NS(data=ByteVec(self.selector + bytes(32)), call_scheme=0xf1, target='0x1234', fun_info=info)
            self.args = NS(cache_solver=False, test_parallel=False, solver_threads=1, panic_error_codes={'*'})
            self.ctx = NS(info=info, args=self.args, max_call_depth=0)
            self.path = sevm.Path(z3.Solver())
            x = z3.BitVec('review_x', 256)
            self.path.append(x == 7, branching=False)
            self.ex = NS(context=NS(message=copy.deepcopy(self.message), depth=1,
                                   output=NS(error=None, return_scheme=0xf3, data=ByteVec()), is_stuck=lambda: False),
                         callback=None, path=self.path, is_panic_of=lambda _: False)
            self.obs = observer_mod.EndpointObserver(self.directory, Path('/not-executed'), 1, 32,
                        threading.Lock(), lambda _: False, solve.refine)
            self.calls = []
            def synthetic_query(directory, stem, smt, with_model=False):
                self.calls.append((smt, with_model))
                return {'status': 'SAT', 'exitCode': 0, 'artifacts': {}, 'withModel': with_model}
            self.obs.query = synthetic_query

        def observe(self):
            self.obs.observe(self.ctx, self.ex, 0, self.message)
            return self.obs.rows[self.signature]

        def test_complete_top_level_uses_actual_uncached_constraints(self):
            before_constraints = tuple((x.get_id(), flag) for x, flag in self.path.conditions.items())
            row = self.observe()
            self.assertTrue(row['satWitness'])
            self.assertEqual([x[1] for x in self.calls], [False, True])
            self.assertEqual(self.calls[0][0], self.calls[1][0])
            parsed = z3.parse_smt2_string(self.calls[0][0])
            self.assertEqual(len(parsed), 1)
            self.assertIn('review_x', parsed[0].sexpr())
            self.assertEqual(before_constraints, tuple((x.get_id(), flag) for x, flag in self.path.conditions.items()))

        def test_path_serialization_retains_false_flag_conditions(self):
            y = z3.BitVec('review_y', 256)
            self.path.append(y == 9, branching=True)
            self.observe()
            self.assertEqual(len(z3.parse_smt2_string(self.calls[0][0])), 2)

        def test_arithmetic_refinement_preserves_hash_and_evm_zero_division(self):
            text = ('(declare-fun f_evm_bvudiv_8 ((_ BitVec 8) (_ BitVec 8)) (_ BitVec 8))\n'
                    '(declare-fun f_evm_bvmul_8 ((_ BitVec 8) (_ BitVec 8)) (_ BitVec 8))\n'
                    '(declare-fun f_sha3_8 ((_ BitVec 8)) (_ BitVec 256))\n'
                    '(assert (= (f_evm_bvudiv_8 #x07 #x00) #x00))\n'
                    '(assert (= (f_evm_bvmul_8 #x80 #x02) #x00))\n')
            query = sevm.SMTQuery(text, ['a', 'b'])
            refined = solve.refine(query)
            self.assertEqual(query.smtlib, text)
            self.assertEqual(refined.assertions, query.assertions)
            self.assertIn('(declare-fun f_sha3_8', refined.smtlib)
            self.assertNotIn('(declare-fun f_evm_', refined.smtlib)
            self.assertTrue(all(z3.is_true(z3.simplify(c)) for c in z3.parse_smt2_string(refined.smtlib)))

        def test_nested_or_prior_transaction_endpoint_rejected(self):
            for field in ['depth', 'callback', 'prior']:
                with self.subTest(field=field):
                    self.ex.context.depth = 2 if field == 'depth' else 1
                    self.ex.callback = object() if field == 'callback' else None
                    self.ctx.max_call_depth = 1 if field == 'prior' else 0
                    with self.assertRaises(RuntimeError): self.observe()
            self.assertEqual(self.calls, [])

        def test_mismatched_selected_message_rejected(self):
            self.ex.context.message.data = ByteVec(b'bad!' + bytes(32))
            with self.assertRaises(RuntimeError): self.observe()
            self.assertEqual(self.calls, [])

        def test_revert_never_becomes_normal_witness(self):
            self.ex.context.output.error = RuntimeError('synthetic revert')
            self.ex.context.output.return_scheme = 0xfd
            self.assertEqual(self.observe()['endpointCounts']['errorTerminalCandidates'], 1)
            self.assertEqual(self.calls, [])

        def test_panic_and_global_fail_precede_normal_endpoint(self):
            self.ex.is_panic_of = lambda _: True
            self.assertEqual(self.observe()['endpointCounts']['panicOrGlobalFailCandidates'], 1)
            self.assertEqual(self.calls, [])

        def test_stuck_precedes_error_terminal(self):
            self.ex.context.is_stuck = lambda: True
            self.ex.context.output.error = RuntimeError('synthetic stuck')
            self.assertEqual(self.observe()['endpointCounts']['stuckCandidates'], 1)
            self.assertEqual(self.calls, [])

        def test_non_return_non_stop_rejected(self):
            self.ex.context.output.return_scheme = 0xff
            with self.assertRaises(RuntimeError): self.observe()

        def test_cached_or_parallel_witness_mode_rejected(self):
            self.args.cache_solver = True
            with self.assertRaises(RuntimeError): self.observe()

        def test_unknown_model_cannot_set_sat_witness(self):
            def synthetic_query(directory, stem, smt, with_model=False):
                return {'status': 'UNKNOWN' if with_model else 'SAT', 'exitCode': 0, 'withModel': with_model}
            self.obs.query = synthetic_query
            self.assertFalse(self.observe()['satWitness'])

        def test_unresolved_arithmetic_abstraction_rejected(self):
            self.obs.refine = lambda q: sevm.SMTQuery(q.smtlib + '\n(declare-fun f_evm_fake () Bool)', q.assertions)
            with self.assertRaises(RuntimeError): self.observe()

        def test_solver_status_parser_fails_closed(self):
            for raw, code, expected in [('sat\n', 0, 'SAT'), ('unsat\n', 0, 'UNSAT'),
                 ('sat\n(error x)', 0, 'ERROR'), ('unknown\n', 0, 'UNKNOWN'), ('sat\n', 1, 'ERROR'), ('', 0, 'ERROR')]:
                self.assertEqual(observer_mod.result_kind(raw, code), expected)

        def test_worker_assertion_counterexample_unknown_loop_filters(self):
            config = {'harness': 'fixture.sol', 'contract': 'Fixture', 'expectedChecks': ['check_fixture'], 'scope': 'synthetic acceptance controls'}
            row = {'name': self.signature, 'exitcode': 0, 'num_models': 0, 'models': [], 'num_paths': [2, 1, 0], 'num_bounded_loops': 0}
            output = self.directory / 'result.json'
            raw = self.directory / 'raw.txt'
            raw.write_text('[PASS] fixture\n')
            for field, value in [(None, None), ('exitcode', 3), ('num_models', 1), ('models', [{}]),
                                 ('num_paths', [2, 0, 0]), ('num_paths', [2, 1, 1]), ('num_bounded_loops', 1)]:
                changed = dict(row)
                if field: changed[field] = value
                output.write_text(json.dumps({'exitcode': 0, 'test_results': {'fixture.sol:Fixture': [changed]}}))
                result = worker.validate_result(output, raw, config, 0)
                self.assertEqual(result['status'], 'INCOMPLETE_OR_FAILED' if field else 'ASSERTION_CHECKS_PASS_NONVACUITY_PENDING')
            output.write_text(json.dumps({'exitcode': 0, 'test_results': {'fixture.sol:Fixture': [row]}}))
            for marker in ['unknown', 'unsupported', 'not been fully explored', 'loop unrolling bound', '[TIMEOUT]', '[ERROR]']:
                raw.write_text(marker)
                self.assertEqual(worker.validate_result(output, raw, config, 0)['status'], 'INCOMPLETE_OR_FAILED')

    log = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Controls)
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    (folder / 'controls.log').write_text(log.getvalue())
    after = {str((TOOL / name).relative_to(ROOT)): sha((TOOL / name).read_bytes()) for name in FILES}
    report = {'scope': 'Independent synthetic observer/acceptance controls; no compiler, contract or solver process executed',
              'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
              'allControlsPassed': result.wasSuccessful(), 'runner': {'path': str(Path(__file__).relative_to(ROOT)), 'sha256': sha(Path(__file__).read_bytes())},
              'reviewedBefore': before, 'reviewedAfter': after, 'reviewedFilesUnchanged': before == after,
              'pinnedHalmosModules': pins, 'limitations': ['Synthetic status/model fixtures are not protocol evidence.', 'Ground-term simplification and SMT parsing do not constitute source proof.']}
    (folder / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(log.getvalue())
    print(json.dumps({'evidence': str(folder), 'tests': result.testsRun, 'success': result.wasSuccessful(), 'filesUnchanged': before == after}, indent=2))
    return 0 if result.wasSuccessful() and before == after else 1


if __name__ == '__main__':
    raise SystemExit(main())
