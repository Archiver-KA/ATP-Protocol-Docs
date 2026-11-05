"""Independent retained scoped-run validation. No compiler, prover, solver or WSL."""
from __future__ import annotations
import ast
from collections import namedtuple
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOLVE = ROOT / '.audit-tools/halmos-v24-cache/archive-v0/TtGFl8wvihLPVdNm/halmos/solve.py'
KNOWN_HARNESS = {
    'vault': '039ade305a0c7c2ca5e409fc6077853e9013105625c22ee422c33dfa945c3873',
    'composition': '4d9b9100468105a91bfc8472b6f726dccde3dfcdfe9c7cd2375d726cc1bae328',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, message):
    if not value:
        raise ValueError(message)


def main():
    run = (ROOT / sys.argv[1]).resolve()
    need(run.is_relative_to(ROOT / 'formal/atp-v24/toolchain/halmos/runs'), 'Not a retained source-proof run')
    files = {p.relative_to(run).as_posix(): p.read_bytes() for p in sorted(run.rglob('*')) if p.is_file()}
    before = {name: sha(raw) for name, raw in files.items()}
    read = lambda name: json.loads(files[name])
    status, host, config = read('worker-status.json'), read('host-status.json'), read('run-config.json')
    need(status['status'] == 'SOURCE_CHECKED_SCOPED' and host['mode'] == 'execute', 'Review requires a terminal scoped source-check record')
    checks = []
    def check(name, value):
        checks.append({'check': name, 'matches': bool(value)})
    def archive(name):
        captured, names = {}, set()
        with tarfile.open(fileobj=io.BytesIO(files[name])) as tar:
            for item in tar:
                path = PurePosixPath(item.name)
                need(item.name not in names and not path.is_absolute() and '..' not in path.parts and
                     (item.isfile() or item.isdir()), 'Unsafe or duplicate archive member')
                names.add(item.name)
                if item.isfile():
                    captured[item.name] = tar.extractfile(item).read()
        return captured
    index = read('artifact-hashes.json')
    check('current artifact index exact path set and hashes', index == {k: v for k, v in before.items() if k != 'artifact-hashes.json'})
    baseline = read('repo-bindings.json')
    check('repository before/baseline/after exact', baseline == read('repo-before.json') == read('repo-after.json') and host['repoBindingsUnchanged'] is True)
    inputs = archive('input.tar')
    input_hashes = {name: sha(raw) for name, raw in inputs.items()}
    check('archive and frozen input before/after match', before['input.tar'] == config['archiveSha256'] and
          input_hashes == read('input-manifest.json') == read('frozen-input-before.json') == read('frozen-input-after.json'))
    source_paths = {name for name in baseline if name.endswith('.sol') or name == 'remappings.txt'}
    check('captured repository input path set and every hash match baseline', set(inputs) - {'foundry.toml'} == source_paths and
          all(input_hashes[name] == baseline[name] for name in source_paths))
    check('original harness unchanged from reviewed pin', sha(inputs[config['harness']]) == KNOWN_HARNESS[config['lane']])
    all_names = sorted(re.findall(r'^\s*function\s+(check_\w+)\s*\(', inputs[config['harness']].decode(), re.M))
    selected = config['expectedChecks']
    pattern = '^(?:' + '|'.join(re.escape(name) for name in selected) + r')\('
    check('exact selection derived from captured unchanged harness', all_names == config['allDeclaredChecks'] and
          bool(selected) and len(selected) == len(set(selected)) and set(selected) <= set(all_names) and
          config['exactCheckPattern'] == pattern and config['allDeclaredChecksSelected'] == (selected == all_names))
    for name in files:
        if name.startswith(('runner-source/', 'toolchain-bindings/')):
            check('archived control matches baseline: ' + name,
                  baseline.get('formal/atp-v24/toolchain/halmos/' + name.split('/', 1)[1]) == before[name])
    check('original Foundry configuration is baseline bound', before['repository-foundry.toml'] == baseline['foundry.toml'])
    tool_before, tool_after = read('tools-before.json'), read('tools-after.json')
    pinned_files = {row['path']: row['sha256'] for row in read('toolchain-bindings/installed-files.json')}
    pinned_links = {row['path']: {key: row[key] for key in ['target', 'resolvedTarget']} for row in read('toolchain-bindings/installed-symlinks.json')}
    check('recorded tool files and symlinks exactly match pins before/after', tool_before == tool_after == {'files': pinned_files, 'symlinks': pinned_links})
    cache_before, cache_after = read('python-cache-before.json'), read('python-cache-after.json')
    check('both recorded fresh cache prefixes remained empty', cache_before == cache_after and
          all(row['empty'] is True and row['symlink'] is False for row in cache_before.values()) and
          all(cache_before['worker'][key] is True for key in ['dontWriteBytecode', 'pythonUnbuffered', 'noUserSite']) and
          status['pythonCachePrefixesStayedEmpty'] is True)
    command = read('execution-started.json')['command']
    host_command = read('host-command.json')['command']
    for kind, cmd in [('worker', host_command), ('namespace', command)]:
        check(kind + ' command binds prefix and no-cache flags', all(value in cmd for value in [
            'PYTHONPYCACHEPREFIX=' + cache_before[kind]['path'], 'PYTHONDONTWRITEBYTECODE=1',
            'PYTHONNOUSERSITE=1', 'PYTHONUNBUFFERED=1', '-i']))
    check('actual proof command exact selected filter and contract', command[command.index('--match-test') + 1] == pattern and
          command[command.index('--contract') + 1] == config['contract'])
    probe = read('preflight.json')
    probe_data = json.loads(probe['stdout'])
    check('recorded namespace/read-only/cache preflight passed', probe['exitCode'] == 0 and
          probe_data['networkIsolated'] is True and probe_data['inputReadOnlyViaEROFS'] is True and
          probe_data['pythonCache']['path'] == cache_before['namespace']['path'] and
          all(probe_data['pythonCache'][key] is True for key in ['empty', 'dontWriteBytecode', 'pythonUnbuffered', 'noUserSite']))
    result = read('result.json')
    suite = config['harness'] + ':' + config['contract']
    check('successful terminal exits with exactly one selected suite', host['workerExitCode'] == status['processExitCode'] == result['exitcode'] == 0 and
          status['wallTimeout'] is False and status['problems'] == [] and set(result['test_results']) == {suite})
    result_checks = result['test_results'].get(suite, [])
    check('exact selected result set, no missing/extra/duplicate checks', sorted(row['name'].split('(')[0] for row in result_checks) == selected)
    check('every result has normal path and zero blocked/cutoff/model', all(row['exitcode'] == 0 and row['num_models'] == 0 and
          row['models'] == [] and len(row['num_paths']) == 3 and row['num_paths'][0] > 0 and row['num_paths'][1] > 0 and
          row['num_paths'][2] == 0 and row['num_bounded_loops'] == 0 for row in result_checks))
    plain = re.sub(r'\x1b\[[0-9;]*m', '', files['raw-output.txt'].decode())
    pass_names = re.findall(r'^\[PASS\] (check_\w+)\(', plain, re.M)
    incomplete = re.compile(r'\bunknown\b|\bunsupported\b|\bunexplored\b|not been fully explored|loop unrolling bound|\[TIMEOUT\]|\[ERROR\]|\[FAIL\]|Traceback|timed out|INTERNAL_ERROR', re.I)
    check('raw verdicts match exact selected set and no incomplete markers', sorted(pass_names) == selected and not incomplete.search(plain))
    work = archive('work-artifacts.tar.gz')
    selectors, compiled = {}, set()
    build_infos = []
    for name, raw in work.items():
        if '/build-info/' not in name or not name.endswith('.json'):
            continue
        build = json.loads(raw)
        settings = build['input']['settings']
        source_ok = all(path in inputs and set(row) == {'content'} and row['content'].encode() in
                        (inputs[path], inputs[path].replace(b'\r\n', b'\n')) for path, row in build['input']['sources'].items())
        check('compiler input source/settings bindings ' + name, source_ok and build['solcVersion'] == '0.8.24' and
              settings['optimizer'] == {'enabled': True, 'runs': 500} and settings['viaIR'] is True and settings['evmVersion'] == 'cancun' and
              settings['metadata']['bytecodeHash'] == 'ipfs' and settings['metadata']['appendCBOR'] is True)
        compiled.update(build['input']['sources'])
        contract = build['output']['contracts'].get(config['harness'], {}).get(config['contract'])
        if contract:
            selectors.update(contract['evm']['methodIdentifiers'])
        build_infos.append({'path': name, 'sha256': sha(raw), 'sourceCount': len(build['input']['sources'])})
    check('captured harness included in retained build and selectors', config['harness'] in compiled and all(row['name'] in selectors for row in result_checks))
    witness = read('witnesses/report.json')
    check('observer hash/errors/check set exact', witness['observerSha256'] == before['runner-source/source-proof-observer.py'] and witness['errors'] == [] and
          set(witness['checks']) == {row['name'] for row in result_checks})
    solve_raw = SOLVE.read_bytes()
    check('inspected upstream refinement exact pinned source', sha(solve_raw) == witness['pinnedHalmosModules']['solve.py'] == 'bf481deb6a8d82c35cec80354162556c4eb025fa42bf92bfa15d7b7a567f175a')
    SMTQuery = namedtuple('SMTQuery', 'smtlib assertions')
    tree = ast.parse(solve_raw.decode())
    refine_node = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'refine')
    namespace = {'re': re, 'SMTQuery': SMTQuery}
    exec(compile(ast.Module(body=[refine_node], type_ignores=[]), str(SOLVE), 'exec'), namespace)
    witness_rows = []
    for row in result_checks:
        signature = row['name']
        observed = witness['checks'][signature]
        entry, counts = observed['entryBinding'], observed['endpointCounts']
        check(signature + ' top-level entry and endpoint counts', entry['signature'] == signature and entry['selector'] == selectors[signature] and
              entry['callDepth'] == 1 and entry['callbackIsNone'] is True and entry['maxPriorTransactionDepth'] == 0 and entry['callScheme'] == 0xf1 and
              counts['normalCandidates'] == row['num_paths'][1] and sum(counts.values()) == row['num_paths'][0] and counts['stuckCandidates'] == 0)
        has_sat = False
        query_records = []
        for attempt in observed['queries']:
            terminal = attempt['terminal']
            check(signature + ' normal witness terminal', terminal['callDepth'] == 1 and terminal['callbackIsNone'] is True and
                  terminal['errorIsNone'] is True and terminal['returnScheme'] in [0, 0xf3] and terminal['selector'] == selectors[signature])
            original = files['witnesses/' + attempt['originalSmt']]
            suffix = '\n(check-sat)\n'
            need(original.decode().endswith(suffix), 'Unexpected original query wrapper')
            query = original.decode()[:-len(suffix)]
            refined = namespace['refine'](SMTQuery(query, [])).smtlib
            check(signature + ' original path hash and exact refinement flag', sha(original) == attempt['originalSha256'] and
                  attempt['upstreamArithmeticRefinementChangedSmt'] == (refined != query) and not re.search(r'\(declare-fun\s+f_evm_', refined))
            for kind in ['satisfiability', 'model']:
                item = attempt.get(kind)
                if item is None:
                    continue
                raw_artifacts = {name: files['witnesses/' + name] for name in item['artifacts']}
                check(signature + ' ' + kind + ' artifact hashes', all(sha(raw_artifacts[name]) == value for name, value in item['artifacts'].items()))
                smts = [raw.decode() for name, raw in raw_artifacts.items() if name.endswith('.smt2')]
                stdout = [raw.decode() for name, raw in raw_artifacts.items() if name.endswith('.stdout.txt')]
                stderr = [raw.decode() for name, raw in raw_artifacts.items() if name.endswith('.stderr.txt')]
                expected = '(set-option :produce-models true)\n' + refined + suffix + ('(get-model)\n' if kind == 'model' else '')
                check(signature + ' ' + kind + ' exact query and reported raw outcome', smts == [expected] and
                      item['exitCode'] == 0 and item['status'] in ['SAT', 'UNSAT'] and len(stdout) == len(stderr) == 1 and
                      stdout[0].splitlines()[0].strip() == item['status'].lower() and '(error' not in stdout[0] and not stderr[0].strip())
                if kind == 'model' and item['status'] == 'SAT':
                    has_sat = (attempt['satisfiability']['status'] == 'SAT' and item['withModel'] is True and len(stdout[0].splitlines()) > 1)
                query_records.append({'kind': kind, 'status': item['status'], 'exactUpstreamRefinementOnly': smts == [expected]})
        check(signature + ' at least one retained normal SAT model', observed['satWitness'] is True and has_sat)
        witness_rows.append({'signature': signature, 'counts': counts, 'queries': query_records})
    check('worker scope and finite coverage retained', status['allDeclaredChecksSelected'] == config['allDeclaredChecksSelected'] and
          status['requiredFiniteCaseCoverage'] == config['requiredFiniteCaseCoverage'] and status['wholeProtocolProved'] is False and status['deployedBytecodeProved'] is False)
    after = {p.relative_to(run).as_posix(): sha(p.read_bytes()) for p in sorted(run.rglob('*')) if p.is_file()}
    check('all retained evidence unchanged during review', before == after)
    check('pinned refinement implementation unchanged during review', SOLVE.read_bytes() == solve_raw)
    report = {'status': 'SCOPED_RETAINED_EVIDENCE_MATCHES' if all(row['matches'] for row in checks) else 'REVIEW_MISMATCH',
              'run': run.relative_to(ROOT).as_posix(), 'selectedChecks': selected, 'allDeclaredChecksSelected': config['allDeclaredChecksSelected'],
              'recordedSourceDisposition': status['status'], 'requiredFiniteCaseCoverage': config['requiredFiniteCaseCoverage'],
              'compilerInvocations': 0, 'solverInvocations': 0, 'wslInvocations': 0, 'checks': checks,
              'resultChecks': result_checks, 'witnessQueries': witness_rows, 'buildInfos': build_infos,
              'inputArchiveSha256': before['input.tar'], 'capturedHarnessSha256': sha(inputs[config['harness']]),
              'recordedToolFiles': len(pinned_files), 'recordedToolSymlinks': len(pinned_links),
              'evidenceHashesBefore': before, 'evidenceHashesAfter': after, 'reviewerSha256': sha(Path(__file__).read_bytes()),
              'pinnedRefinementSourceSha256': sha(solve_raw),
              'limitations': ['Read-only evidence review; no independent solver/EVM replay.',
                              'Acceptance applies only to the explicitly selected checks and original harness assumptions.',
                              'Normal SAT is existential under the symbolic model and does not establish every finite scenario.',
                              'Retained tool/cache records are validated; historical imports are not independently traced.',
                              'Prior failed runs remain failed; no whole-protocol, deployed-bytecode or liveness claim.']}
    folder = HERE / 'runs' / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ') + '-' + config['lane'])
    folder.mkdir(parents=True, exist_ok=False)
    output = folder / 'result.json'
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'result': str(output), 'sha256': sha(output.read_bytes()), 'status': report['status'],
                      'checks': len(checks), 'mismatches': [row for row in checks if not row['matches']]}, indent=2))
    return 0 if all(row['matches'] for row in checks) else 1


if __name__ == '__main__':
    raise SystemExit(main())
