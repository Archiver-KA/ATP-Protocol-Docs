"""Linux staging/isolation worker. --prepare-only never launches Forge or Halmos."""
from __future__ import annotations

import argparse
import errno
import fcntl
import hashlib
import json
import os
import re
import resource
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LINUX = Path('/home/orina/.local/share/atp-halmos-v24')
TOOLS = ROOT / '.audit-tools/halmos-v24-tools'
VENV = LINUX / 'venv'
INCOMPLETE = re.compile(
    r'\bunknown\b|\bunsupported\b|\bunexplored\b|not been fully explored|'
    r'loop unrolling bound|\[TIMEOUT\]|\[ERROR\]|\[FAIL\]|Traceback|timed out|INTERNAL_ERROR', re.I)


def sha(path: Path) -> str:
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8'))


def empty_cache_prefix(prefix: Path) -> dict:
    if prefix.is_symlink() or not prefix.is_dir() or any(prefix.iterdir()):
        raise RuntimeError(f'Python cache prefix must be an existing empty non-symlink directory: {prefix}')
    return {'path': str(prefix), 'empty': True, 'symlink': False}


def active_python_cache() -> dict:
    prefix = os.environ.get('PYTHONPYCACHEPREFIX')
    if (not prefix or sys.pycache_prefix != prefix or not sys.dont_write_bytecode
            or os.environ.get('PYTHONUNBUFFERED') != '1' or not sys.flags.no_user_site):
        raise RuntimeError('Python cache/no-write/no-user-site/unbuffered launch guard is missing')
    return {**empty_cache_prefix(Path(prefix)), 'dontWriteBytecode': True,
            'pythonUnbuffered': True, 'noUserSite': True}


def actual_inputs(directory: Path) -> dict[str, str]:
    values = {}
    for path in sorted(directory.rglob('*')):
        if path.is_symlink():
            raise RuntimeError(f'Unexpected symlink in frozen inputs: {path}')
        if path.is_file():
            values[path.relative_to(directory).as_posix()] = sha(path)
    return values


def tool_binding() -> dict[str, object]:
    expected = read_json(HERE / 'installed-files.json')
    observed_files, observed_links = set(), set()
    for directory in (VENV, LINUX / 'python', TOOLS):
        for path in directory.rglob('*'):
            if path.is_symlink():
                observed_links.add(str(path))
            elif path.is_file() and '__pycache__' not in path.parts:
                observed_files.add(str(path))
    if observed_files != {row['path'] for row in expected}:
        raise RuntimeError('Installed tool file set changed, including additions/removals')
    expected_links = read_json(HERE / 'installed-symlinks.json')
    if observed_links != {row['path'] for row in expected_links}:
        raise RuntimeError('Installed tool symlink set changed, including additions/removals')
    files = {}
    for row in expected:
        path = Path(row['path'])
        current = sha(path)
        if current != row['sha256']:
            raise RuntimeError(f'Installed tool file changed: {path}')
        files[str(path)] = current
    links = {}
    for row in expected_links:
        path = Path(row['path'])
        current = {'target': str(path.readlink()), 'resolvedTarget': str(path.resolve())}
        if current != {key: row[key] for key in current}:
            raise RuntimeError(f'Installed tool symlink changed: {path}')
        links[str(path)] = current
    return {'files': files, 'symlinks': links}


def isolation_probe(input_dir: Path) -> None:
    links = json.loads(subprocess.check_output(['/usr/sbin/ip', '-j', 'link'], text=True))
    routes = json.loads(subprocess.check_output(['/usr/sbin/ip', '-j', 'route'], text=True))
    readonly = False
    try:
        (input_dir / '.write-probe').write_text('must not be writable', encoding='ascii')
    except OSError as error:
        readonly = error.errno == errno.EROFS
    else:
        (input_dir / '.write-probe').unlink()
    valid_network = len(links) == 1 and links[0]['ifname'] == 'lo' and links[0]['operstate'] == 'DOWN' and not routes
    record = {'inputReadOnlyViaEROFS': readonly, 'interfaces': links, 'routes': routes,
              'networkIsolated': valid_network, 'addressSpaceLimit': resource.getrlimit(resource.RLIMIT_AS),
              'cpuAffinity': sorted(os.sched_getaffinity(0)), 'buildsRun': 0, 'proofsRun': 0,
              'pythonCache': active_python_cache()}
    print(json.dumps(record))
    if not readonly or not valid_network:
        raise SystemExit(2)


def stage(run_dir: Path, config: dict) -> tuple[Path, Path, Path]:
    if not re.fullmatch(r'\d{8}T\d{12}Z-(award|vault|composition)', config['runId']):
        raise RuntimeError('Unexpected run identifier')
    linux_run = LINUX / 'runs' / config['runId']
    if str(linux_run) != config['linuxRunDir']:
        raise RuntimeError('Linux run path mismatch')
    archive = run_dir / 'input.tar'
    if sha(archive) != config['archiveSha256']:
        raise RuntimeError('Input archive hash mismatch')
    input_dir, work = linux_run / 'input', linux_run / 'work'
    input_dir.mkdir(parents=True, exist_ok=True)
    for suffix in ('cache', 'out', 'tmp', 'xdg-cache', 'xdg-config', 'user-root'):
        (work / suffix).mkdir(parents=True, exist_ok=True)
    expected = read_json(run_dir / 'input-manifest.json')
    if not any(input_dir.iterdir()):
        with tarfile.open(archive, 'r') as tar:
            names = set()
            for entry in tar.getmembers():
                name = entry.name
                if name in names or Path(name).is_absolute() or '..' in Path(name).parts or not (entry.isfile() or entry.isdir()):
                    raise RuntimeError(f'Unsafe archive member: {name}')
                if entry.isfile() and name not in expected:
                    raise RuntimeError(f'Archive member outside allowlist: {name}')
                if entry.isdir() and name not in ('_empty_src', '_empty_script'):
                    raise RuntimeError(f'Unexpected empty directory: {name}')
                names.add(name)
            tar.extractall(input_dir, filter='data')
    if actual_inputs(input_dir) != expected:
        raise RuntimeError('Frozen input hash mismatch or unexpected input file')
    return linux_run, input_dir, work


def child_limits(config: dict) -> None:
    limit = config['limits']['addressSpaceMiBPerProcess'] * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    # Per-process CPU ceiling plus an independent parent wall-clock timeout.
    cpu_limit = config['limits']['wallSeconds']
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit))
    cpus = sorted(os.sched_getaffinity(0))[:config['limits']['cpuCount']]
    os.sched_setaffinity(0, cpus)


def namespace_command(input_dir: Path, work: Path, cache_prefix: Path, command: list[str]) -> list[str]:
    empty_cache_prefix(cache_prefix)
    return ['unshare', '--user', '--map-root-user', '--net', '--mount', '--propagation', 'private', '--',
            'bash', str(HERE / 'source-proof-entry.sh'), str(input_dir), str(work / 'user-root'),
            'env', '-i', f'PATH={VENV}/bin:{TOOLS}:/usr/bin:/bin', 'LANG=C.UTF-8',
            'PYTHONNOUSERSITE=1', 'PYTHONDONTWRITEBYTECODE=1', 'PYTHON_DOTENV_DISABLED=1',
            'PYTHONUNBUFFERED=1', f'PYTHONPYCACHEPREFIX={cache_prefix}',
            f'XDG_CACHE_HOME={work}/xdg-cache', f'XDG_CONFIG_HOME={work}/xdg-config',
            f'TMPDIR={work}/tmp', f'FOUNDRY_CACHE_PATH={work}/cache', f'FOUNDRY_OUT={work}/out',
            f'FOUNDRY_SOLC={TOOLS}/solc-0.8.24', 'FOUNDRY_OFFLINE=true', 'FOUNDRY_FFI=false',
            *command]


def validate_result(result_path: Path, raw_path: Path, config: dict, exit_code: int) -> dict:
    problems = []
    if exit_code != 0:
        problems.append(f'process exit {exit_code}')
    if not result_path.is_file():
        return {'status': 'INCOMPLETE_OR_FAILED', 'problems': problems + ['missing Halmos result.json']}
    result = read_json(result_path)
    if result.get('exitcode') != 0:
        problems.append(f'Halmos exitcode {result.get("exitcode")}')
    suites = result.get('test_results')
    expected_suite = f'{config["harness"]}:{config["contract"]}'
    if not isinstance(suites, dict) or set(suites) != {expected_suite}:
        return {'status': 'INCOMPLETE_OR_FAILED', 'problems': problems + ['unexpected/missing contract suite'],
                'observedSuites': list(suites) if isinstance(suites, dict) else None}
    checks = suites[expected_suite]
    names = [row.get('name', '').split('(')[0] for row in checks]
    if sorted(names) != config['expectedChecks']:
        problems.append('missing, extra or duplicate source checks')
    for row in checks:
        name = row.get('name')
        paths = row.get('num_paths')
        if row.get('exitcode') != 0 or row.get('num_models') != 0 or row.get('models') != []:
            problems.append(f'{name}: non-PASS, missing model information or counterexample')
        if not isinstance(paths, list) or len(paths) != 3 or paths[0] <= 0 or paths[1] <= 0 or paths[2] != 0:
            problems.append(f'{name}: zero successful paths, blocked paths or missing path coverage')
        if row.get('num_bounded_loops') != 0:
            problems.append(f'{name}: incomplete/missing loop coverage')
    raw = raw_path.read_text(encoding='utf-8', errors='replace')
    incomplete_lines = [line for line in raw.splitlines() if INCOMPLETE.search(line)]
    if incomplete_lines:
        problems.append('raw output contains incomplete/unsupported/error markers')
    path_counts = {row['name']: {'total': row['num_paths'][0], 'normal': row['num_paths'][1],
                  'blocked': row['num_paths'][2],
                  'nonNormalNonBlockedCandidates': row['num_paths'][0] - row['num_paths'][1] - row['num_paths'][2]}
                   for row in checks if isinstance(row.get('num_paths'), list) and len(row['num_paths']) == 3}
    return {'status': 'ASSERTION_CHECKS_PASS_NONVACUITY_PENDING' if not problems else 'INCOMPLETE_OR_FAILED',
            'problems': problems, 'rawIncompleteMarkers': incomplete_lines, 'checks': checks,
            'pathCounts': path_counts, 'remainderIsNotExactRevertCount': True,
            'scope': config['scope'], 'wholeProtocolProved': False, 'deployedBytecodeProved': False}


def validate_witnesses(directory: Path, checks: list[dict]) -> dict:
    from eth_hash.auto import keccak
    problems = []
    if not (directory / 'report.json').is_file():
        return {'complete': False, 'problems': ['missing terminal-path SAT witness report']}
    report = read_json(directory / 'report.json')
    if report.get('observerSha256') != sha(HERE / 'source-proof-observer.py') or report.get('errors') != []:
        problems.append('observer hash mismatch or observation errors')
    rows = report.get('checks', {})
    if set(rows) != {check['name'] for check in checks}:
        problems.append('witness/check signature set differs')
    for check in checks:
        name = check['name']
        row = rows.get(name, {})
        entry = row.get('entryBinding', {})
        expected_selector = keccak(name.encode())[:4].hex()
        if (entry.get('signature') != name or entry.get('selector') != expected_selector
                or entry.get('callDepth') != 1 or entry.get('maxPriorTransactionDepth') != 0
                or entry.get('callbackIsNone') is not True or entry.get('callScheme') != 0xf1):
            problems.append(f'{name}: terminal witness is not bound to the top-level selected check')
        counts = row.get('endpointCounts', {})
        paths = check.get('num_paths', [])
        if len(paths) != 3 or counts.get('normalCandidates') != paths[1] or sum(counts.values()) != paths[0]:
            problems.append(f'{name}: observed endpoint counts differ from Halmos')
        has_sat_model = False
        for attempt in row.get('queries', []):
            terminal = attempt.get('terminal', {})
            if (terminal.get('callDepth') != 1 or terminal.get('callbackIsNone') is not True
                    or terminal.get('errorIsNone') is not True or terminal.get('returnScheme') not in (0, 0xf3)
                    or terminal.get('selector') != expected_selector):
                problems.append(f'{name}: witness endpoint did not complete normally at top level')
            original = directory / attempt['originalSmt']
            if not original.resolve().is_relative_to(directory.resolve()) or sha(original) != attempt['originalSha256']:
                problems.append(f'{name}: original path SMT mismatch')
            for key in ('satisfiability', 'model'):
                query = attempt.get(key)
                if query is None:
                    continue
                if query.get('status') not in ('SAT', 'UNSAT') or query.get('exitCode') != 0:
                    problems.append(f'{name}: witness {key} returned {query.get("status")}')
                stdout_found = False
                if (sum(path.endswith('.smt2') for path in query.get('artifacts', {})) != 1
                        or sum(path.endswith('.stdout.txt') for path in query.get('artifacts', {})) != 1
                        or sum(path.endswith('.stderr.txt') for path in query.get('artifacts', {})) != 1):
                    problems.append(f'{name}: missing or duplicate raw SMT/solver artifacts')
                for relative, digest in query.get('artifacts', {}).items():
                    artifact = directory / relative
                    if not artifact.resolve().is_relative_to(directory.resolve()) or sha(artifact) != digest:
                        problems.append(f'{name}: witness artifact mismatch')
                        continue
                    if relative.endswith('.stdout.txt'):
                        stdout_found = True
                        lines = [line.strip() for line in artifact.read_text().splitlines() if line.strip()]
                        if not lines or lines[0] != query['status'].lower() or '(error' in artifact.read_text():
                            problems.append(f'{name}: solver stdout does not support witness classification')
                        if key == 'model' and (len(lines) < 2 or not lines[1].startswith('(')):
                            problems.append(f'{name}: SAT model output is missing')
                    if relative.endswith('.stderr.txt') and artifact.read_text().strip():
                        problems.append(f'{name}: solver emitted stderr')
                if not stdout_found:
                    problems.append(f'{name}: missing witness solver stdout')
            if (attempt.get('satisfiability', {}).get('status') == 'SAT'
                    and attempt.get('model', {}).get('status') == 'SAT'
                    and attempt.get('model', {}).get('withModel') is True):
                has_sat_model = True
        if row.get('satWitness') is not True or not has_sat_model:
            problems.append(f'{name}: no SAT normal-terminal model')
    return {'complete': not problems, 'problems': problems, 'report': report,
            'scope': 'Existential normal-path feasibility under the pinned Halmos model, not concrete EVM replay'}


def run(args: argparse.Namespace) -> None:
    run_dir = args.run_dir.resolve()
    config = read_json(run_dir / 'run-config.json')
    linux_run, input_dir, work = stage(run_dir, config)
    worker_cache = active_python_cache()
    if (Path(worker_cache['path']).parent != linux_run
            or not re.fullmatch(r'worker-pycache-\d{8}T\d{12}Z', Path(worker_cache['path']).name)):
        raise RuntimeError('Outer Python cache prefix is not a fresh runner-owned invocation path')
    namespace_cache = Path(tempfile.mkdtemp(prefix='namespace-pycache-', dir=work))
    cache_before = {'worker': worker_cache, 'namespace': empty_cache_prefix(namespace_cache)}
    write_json(run_dir / 'python-cache-before.json', cache_before)
    source_before = actual_inputs(input_dir)
    write_json(run_dir / 'frozen-input-before.json', source_before)
    probe_command = namespace_command(input_dir, work, namespace_cache, [str(VENV / 'bin/python'), str(Path(__file__).resolve()),
                                                       '--isolation-probe', str(input_dir)])
    probe = subprocess.run(probe_command, capture_output=True, text=True, timeout=60,
                           preexec_fn=lambda: child_limits(config))
    write_json(run_dir / 'preflight.json', {'command': probe_command, 'exitCode': probe.returncode,
                                           'stdout': probe.stdout, 'stderr': probe.stderr,
                                           'sourceBuildsRun': 0, 'proofsRun': 0})
    if probe.returncode:
        raise RuntimeError(f'Isolation preflight failed: {probe.stderr or probe.stdout}')
    if not args.execute:
        write_json(run_dir / 'python-cache-after.json', {
            'worker': active_python_cache(), 'namespace': empty_cache_prefix(namespace_cache)})
        write_json(run_dir / 'worker-status.json', {'status': 'PREPARED_ONLY', 'linuxRunDir': str(linux_run),
                                                    'sourceBuildsRun': 0, 'proofsRun': 0})
        print(json.dumps({'status': 'PREPARED_ONLY', 'runId': config['runId'],
                          'inputFiles': len(source_before), 'expectedChecks': len(config['expectedChecks'])}), flush=True)
        return
    lock = (LINUX / 'source-proof-active.lock').open('a+')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError('Another source-proof runner holds the local proof lock')
    if (run_dir / 'execution-started.json').exists():
        raise RuntimeError('This snapshot already has an execution attempt; prepare a fresh run')
    tools_before = tool_binding()
    write_json(run_dir / 'tools-before.json', tools_before)
    limits = config['limits']
    command = namespace_command(input_dir, work, namespace_cache, [str(VENV / 'bin/python'), str(HERE / 'source-proof-observer.py'),
        '--witness-dir', str(work / 'witnesses'), '--timeout-seconds', str(limits['normalWitnessTimeoutSeconds']),
        '--solver-memory-mib', str(limits['solverMemoryMiB']), '--', '--root', str(input_dir),
        '--contract', config['contract'], '--function', 'check_', '--panic-error-codes', '*',
        '--match-test', config['exactCheckPattern'],
        '--forge-build-out', str(work / 'out'), '--solver', 'z3', '--solver-threads', '1',
        '--solver-timeout-branching', f'{limits["branchingTimeoutSeconds"]}s',
        '--solver-timeout-assertion', f'{limits["assertionTimeoutSeconds"]}s',
        '--solver-max-memory', str(limits['solverMemoryMiB']), '--loop', str(limits['loopBound']),
        '--width', '0', '--depth', '0',
        '--statistics', '--no-status', '--json-output', str(work / 'result.json')])
    raw_path = run_dir / 'raw-output.txt'
    started = datetime.now(timezone.utc).isoformat()
    timed_out = False
    with raw_path.open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, cwd=input_dir,
                                   start_new_session=True, preexec_fn=lambda: child_limits(config))
        write_json(run_dir / 'execution-started.json', {'startedAt': started, 'command': command,
                                                       'pid': process.pid, 'limits': limits})
        print(f'SOURCE_PROOF_PID={process.pid}', flush=True)
        try:
            exit_code = process.wait(timeout=limits['wallSeconds'])
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            exit_code = 124
    source_after = actual_inputs(input_dir)
    tools_after = tool_binding()
    cache_after = {'worker': active_python_cache(), 'namespace': empty_cache_prefix(namespace_cache)}
    write_json(run_dir / 'python-cache-after.json', cache_after)
    write_json(run_dir / 'frozen-input-after.json', source_after)
    write_json(run_dir / 'tools-after.json', tools_after)
    if (work / 'result.json').exists():
        shutil.copyfile(work / 'result.json', run_dir / 'result.json')
    if (work / 'witnesses').exists():
        shutil.copytree(work / 'witnesses', run_dir / 'witnesses')
    # Keep the exact compiler outputs, build-info, caches and SMT failure artifacts.
    with tarfile.open(run_dir / 'work-artifacts.tar.gz', 'w:gz') as tar:
        for name in ('out', 'cache', 'tmp'):
            tar.add(work / name, arcname=name)
    disposition = validate_result(run_dir / 'result.json', raw_path, config, exit_code)
    witness = validate_witnesses(run_dir / 'witnesses', disposition.get('checks', []))
    disposition['normalPathNonvacuity'] = witness
    disposition['problems'].extend(witness['problems'])
    if disposition['status'] == 'ASSERTION_CHECKS_PASS_NONVACUITY_PENDING' and witness['complete']:
        disposition['status'] = 'SOURCE_CHECKED_SCOPED'
    else:
        disposition['status'] = 'INCOMPLETE_OR_FAILED'
    if source_before != source_after or tools_before != tools_after:
        disposition['status'] = 'INCOMPLETE_OR_FAILED'
        disposition['problems'].append('Frozen source or toolchain changed during execution')
    disposition.update({'processExitCode': exit_code, 'wallTimeout': timed_out,
                        'startedAt': started, 'completedAt': datetime.now(timezone.utc).isoformat(),
                        'sourceBindingsUnchanged': source_before == source_after,
                        'toolBindingsUnchanged': tools_before == tools_after,
                        'pythonCachePrefixesStayedEmpty': cache_before == cache_after,
                        'allDeclaredChecksSelected': config['allDeclaredChecksSelected'],
                        'requiredFiniteCaseCoverage': config['requiredFiniteCaseCoverage']})
    write_json(run_dir / 'worker-status.json', disposition)
    print(json.dumps({'status': disposition['status'], 'checks': len(disposition.get('checks', [])),
                      'problems': disposition['problems']}), flush=True)
    if disposition['status'] != 'SOURCE_CHECKED_SCOPED':
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path)
    parser.add_argument('--isolation-probe', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--prepare-only', action='store_true')
    mode.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if args.isolation_probe:
        isolation_probe(args.isolation_probe)
        return
    if not args.run_dir:
        parser.error('--run-dir is required')
    try:
        run(args)
    except Exception as error:
        write_json(args.run_dir / 'worker-error.json', {'status': 'INCOMPLETE_OR_FAILED', 'error': repr(error),
                                                       'at': datetime.now(timezone.utc).isoformat()})
        raise


if __name__ == '__main__':
    main()
