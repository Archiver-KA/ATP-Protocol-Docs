"""Observe Halmos endpoints without changing states, assertions or path constraints."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import re
import subprocess
import sys
import threading
from collections import Counter
from pathlib import Path

PINNED_MODULES = {
    '__main__.py': '49adc2f633fd56d3900c8990bdd99de26e25314716f31c1e9f7d4b16d9296876',
    'sevm.py': '89c29b200c4e94ef4321243d6eb801d1c4b36ca9504f1d822cfd0bcbd5e0edc4',
    'solve.py': 'bf481deb6a8d82c35cec80354162556c4eb025fa42bf92bfa15d7b7a567f175a',
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def result_kind(stdout: str, return_code: int) -> str:
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    if return_code != 0 or not lines:
        return 'ERROR'
    if lines[0] == 'sat' and '(error' not in stdout:
        return 'SAT'
    if lines[0] == 'unsat' and '(error' not in stdout:
        return 'UNSAT'
    if lines[0] == 'unknown' or any('timeout' in line.lower() for line in lines):
        return 'UNKNOWN'
    return 'ERROR'


class EndpointObserver:
    def __init__(self, output: Path, solver: Path, timeout: int, memory: int, lock: threading.Lock,
                 global_fail, refine):
        self.output, self.solver, self.timeout, self.memory = output, solver, timeout, memory
        self.lock, self.global_fail, self.refine = lock, global_fail, refine
        self.rows, self.errors = {}, []
        self.output.mkdir(parents=True, exist_ok=True)

    def save(self):
        report = {'schemaVersion': 1, 'observerSha256': sha(Path(__file__).read_bytes()),
                  'pinnedHalmosModules': PINNED_MODULES, 'halmosVersion': '0.3.3',
                  'scope': 'SAT under the pinned Halmos symbolic model; not a concrete EVM replay',
                  'stateOrAssertionSemanticsModified': False, 'maxConcurrentExternalSolvers': 1,
                  'timeoutSeconds': self.timeout, 'solverMemoryMiB': self.memory,
                  'errors': self.errors, 'checks': self.rows}
        (self.output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')

    def query(self, directory: Path, stem: str, smt: str, with_model: bool = False) -> dict:
        path = directory / f'{stem}.smt2'
        full_smt = '(set-option :produce-models true)\n' + smt + '\n(check-sat)\n'
        if with_model:
            full_smt += '(get-model)\n'
        path.write_text(full_smt, encoding='utf-8')
        command = [str(self.solver), '-smt2', f'-memory:{self.memory}', str(path)]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=self.timeout)
            stdout, stderr, code = result.stdout, result.stderr, result.returncode
            status = result_kind(stdout, code)
            if stderr.strip():
                status = 'ERROR'
        except subprocess.TimeoutExpired as error:
            stdout = error.stdout or ''
            stderr = error.stderr or ''
            stdout = stdout.decode(errors='replace') if isinstance(stdout, bytes) else stdout
            stderr = stderr.decode(errors='replace') if isinstance(stderr, bytes) else stderr
            code, status = 124, 'TIMEOUT'
        out, err = directory / f'{stem}.stdout.txt', directory / f'{stem}.stderr.txt'
        out.write_text(stdout, encoding='utf-8')
        err.write_text(stderr, encoding='utf-8')
        artifacts = {str(p.relative_to(self.output)): sha(p.read_bytes()) for p in (path, out, err)}
        return {'status': status, 'command': command, 'exitCode': code, 'artifacts': artifacts,
                'withModel': with_model}

    def observe(self, ctx, ex, path_index: int, message):
        signature = ctx.info.sig
        if not signature or not signature.startswith('check_'):
            raise RuntimeError(f'Unexpected observed entrypoint: {signature}')
        row = self.rows.setdefault(signature, {'endpointCounts': {'normalCandidates': 0,
            'panicOrGlobalFailCandidates': 0, 'stuckCandidates': 0, 'errorTerminalCandidates': 0},
            'errorTerminalTypes': {}, 'queries': [], 'satWitness': False})
        current = ex.context.message
        selector_bytes = current.data[0:4].unwrap()
        selector = selector_bytes.hex() if isinstance(selector_bytes, bytes) else None
        expected_selector = ctx.info.selector.removeprefix('0x').lower()
        # Branches deepcopy CallContext, so bind message semantics rather than Python identity.
        if (ctx.max_call_depth != 0 or ex.context.depth != 1 or ex.callback is not None
                or current.fun_info != ctx.info or current.call_scheme != message.call_scheme
                or str(current.target) != str(message.target) or selector != expected_selector
                or current.data != message.data):
            raise RuntimeError('Endpoint is not the selected completed top-level check invocation')
        row['entryBinding'] = {'contractName': ctx.info.contract_name, 'functionName': ctx.info.name,
                               'signature': signature, 'selector': selector, 'callDepth': ex.context.depth,
                               'maxPriorTransactionDepth': ctx.max_call_depth,
                               'callScheme': current.call_scheme, 'target': str(current.target),
                               'callbackIsNone': True}
        # This ordering is the pinned run_test classification (__main__.py lines 1083-1125).
        if ex.is_panic_of(ctx.args.panic_error_codes) or self.global_fail(ex.context):
            row['endpointCounts']['panicOrGlobalFailCandidates'] += 1
            return
        if ex.context.is_stuck():
            row['endpointCounts']['stuckCandidates'] += 1
            return
        if ex.context.output.error:
            row['endpointCounts']['errorTerminalCandidates'] += 1
            name = type(ex.context.output.error).__name__
            row['errorTerminalTypes'][name] = row['errorTerminalTypes'].get(name, 0) + 1
            return
        row['endpointCounts']['normalCandidates'] += 1
        if ex.context.output.return_scheme not in (0x00, 0xf3):
            raise RuntimeError('Normal endpoint is not completed STOP/RETURN')
        if row['satWitness']:
            return
        if ctx.args.cache_solver or ctx.args.test_parallel or ctx.args.solver_threads != 1:
            raise RuntimeError('Observer requires uncached constraints, serial tests and one solver thread')
        if len(row['queries']) >= 16:
            raise RuntimeError('Normal-path witness attempt bound reached without SAT')
        before = tuple((condition.get_id(), flag) for condition, flag in ex.path.conditions.items())
        original = ex.path.to_smt2(ctx.args)
        refined = self.refine(original)
        after = tuple((condition.get_id(), flag) for condition, flag in ex.path.conditions.items())
        if before != after:
            raise RuntimeError('Observer serialization changed path constraints')
        directory = self.output / re.sub(r'[^a-zA-Z0-9_]', '_', signature)
        directory.mkdir(exist_ok=True)
        base = f'path-{path_index:05d}'
        original_file = directory / f'{base}.original.smt2'
        original_file.write_text(original.smtlib + '\n(check-sat)\n', encoding='utf-8')
        # Refinement is upstream's pure SMT arithmetic substitution. It adds no assumptions,
        # does not alter the EVM state and does not constrain symbolic Keccak equality.
        if re.search(r'\(declare-fun\s+f_evm_', refined.smtlib):
            raise RuntimeError('Unrefined arithmetic abstraction remains in witness SMT')
        attempt = {'pathIndex': path_index,
                   'terminal': {'callDepth': ex.context.depth, 'callbackIsNone': True,
                                'returnScheme': ex.context.output.return_scheme,
                                'errorIsNone': ex.context.output.error is None,
                                'outputBytes': len(ex.context.output.data), 'selector': selector},
                   'originalSmt': str(original_file.relative_to(self.output)),
                   'originalSha256': sha(original_file.read_bytes()),
                   'upstreamArithmeticRefinementChangedSmt': original.smtlib != refined.smtlib}
        with self.lock:
            attempt['satisfiability'] = self.query(directory, base + '.check', refined.smtlib)
            if attempt['satisfiability']['status'] == 'SAT':
                attempt['model'] = self.query(directory, base + '.model', refined.smtlib, with_model=True)
                row['satWitness'] = attempt['model']['status'] == 'SAT'
        row['queries'].append(attempt)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--witness-dir', type=Path, required=True)
    parser.add_argument('--timeout-seconds', type=int, default=30)
    parser.add_argument('--solver-memory-mib', type=int, default=1024)
    parser.add_argument('halmos_args', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    import halmos.__main__ as entry
    import halmos.sevm as sevm
    import halmos.solve as solve
    if importlib.metadata.version('halmos') != '0.3.3':
        raise RuntimeError('Unexpected Halmos version')
    for name, expected in PINNED_MODULES.items():
        if sha(Path(entry.__file__).with_name(name).read_bytes()) != expected:
            raise RuntimeError(f'Halmos module differs from reviewed observer pin: {name}')
    solver_lock = threading.Lock()
    observer = EndpointObserver(args.witness_dir, Path(sys.executable).parent / 'z3',
                                args.timeout_seconds, args.solver_memory_mib, solver_lock,
                                entry.is_global_fail_set, solve.refine)
    original_run_message, original_low_level = entry.run_message, solve.solve_low_level

    def serial_solver(*a, **kw):
        with solver_lock:
            return original_low_level(*a, **kw)

    def observed_run_message(ctx, sevm_instance, message, dyn_params):
        for index, ex in enumerate(original_run_message(ctx, sevm_instance, message, dyn_params)):
            try:
                observer.observe(ctx, ex, index, message)
            except Exception as error:
                observer.errors.append({'check': ctx.info.sig, 'pathIndex': index, 'error': repr(error)})
            finally:
                observer.save()
            yield ex  # exact original object; no branch is removed or added

    entry.run_message = observed_run_message
    solve.solve_low_level = serial_solver
    entry.solve_low_level = serial_solver
    halmos_args = args.halmos_args[1:] if args.halmos_args[:1] == ['--'] else args.halmos_args
    sys.argv = ['halmos', *halmos_args]
    try:
        return entry.main()
    finally:
        observer.save()
        entry.run_message = original_run_message
        solve.solve_low_level = original_low_level
        entry.solve_low_level = original_low_level


if __name__ == '__main__':
    raise SystemExit(main())
