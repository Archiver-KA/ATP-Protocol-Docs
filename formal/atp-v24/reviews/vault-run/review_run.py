"""Read retained Vault evidence only; no compiler, solver or retained script execution."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RUN = ROOT / 'formal/atp-v24/toolchain/halmos/runs/20260918T073138701317Z-vault'
HALMOS_MAIN = ROOT / '.audit-tools/halmos-v24-cache/archive-v0/TtGFl8wvihLPVdNm/halmos/__main__.py'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    files = {p.relative_to(RUN).as_posix(): p.read_bytes() for p in sorted(RUN.rglob('*')) if p.is_file()}
    hashes = {name: digest(raw) for name, raw in files.items()}
    checks = []
    def check(name, condition, detail=None):
        checks.append({'check': name, 'matches': bool(condition), 'detail': detail})
    def read(name):
        return json.loads(files[name])
    def archive(name):
        captured, seen, bad = {}, set(), []
        with tarfile.open(fileobj=io.BytesIO(files[name])) as tar:
            for entry in tar:
                path = PurePosixPath(entry.name)
                if entry.name in seen or path.is_absolute() or '..' in path.parts or not (entry.isfile() or entry.isdir()):
                    bad.append(entry.name)
                seen.add(entry.name)
                if entry.isfile():
                    captured[entry.name] = tar.extractfile(entry).read()
        check(name + ': safe unique regular members', not bad, bad)
        return captured

    config, baseline = read('run-config.json'), read('repo-bindings.json')
    for index_name in ['artifact-hashes.json', 'artifact-hashes-at-process-completion.json']:
        index = read(index_name)
        bad = [name for name, expected in index.items() if hashes.get(name) != expected]
        check(index_name + ': every named artifact matches', not bad, {'records': len(index), 'mismatches': bad})
    check('current artifact index exact file set', set(read('artifact-hashes.json')) == set(files) - {'artifact-hashes.json'})
    old_index, new_index = read('artifact-hashes-at-process-completion.json'), read('artifact-hashes.json')
    additions = sorted(set(new_index) - set(old_index))
    check('postprocessing adds only documented three files', additions == [
        'artifact-hashes-at-process-completion.json', 'derive-partial-outcomes.py', 'partial-outcomes.json'])
    check('process-completion artifacts unchanged by postprocessing', all(new_index.get(k) == v for k, v in old_index.items()))
    check('repository baseline/before/after identical', baseline == read('repo-before.json') == read('repo-after.json'))

    captured = archive('input.tar')
    captured_hashes = {name: digest(raw) for name, raw in captured.items()}
    manifest = read('input-manifest.json')
    check('input archive exact SHA256', hashes['input.tar'] == config['archiveSha256'])
    check('input archive matches manifest and both frozen input records',
          captured_hashes == manifest == read('frozen-input-before.json') == read('frozen-input-after.json'))
    expected_sources = {name for name in baseline if name.endswith('.sol') or name == 'remappings.txt'}
    check('captured source/remapping path set matches repository baseline', set(captured) - {'foundry.toml'} == expected_sources)
    mismatches = [name for name in expected_sources if captured_hashes.get(name) != baseline[name]]
    check('every captured source/remapping hash matches baseline', not mismatches, mismatches)
    check('recorded input count exact', len(captured) == config['inputFileCount'] == 363)
    names = sorted(re.findall(r'^\s*function\s+(check_\w+)\s*\(', captured[config['harness']].decode(), re.M))
    check('12 expected checks derived from captured harness', len(names) == 12 and names == config['expectedChecks'])
    control_rows = []
    for prefix in ['runner-source/', 'toolchain-bindings/']:
        for name in sorted(files):
            if name.startswith(prefix):
                baseline_name = 'formal/atp-v24/toolchain/halmos/' + name[len(prefix):]
                control_rows.append({'path': name, 'sha256': hashes[name], 'matchesBaseline': baseline.get(baseline_name) == hashes[name]})
    check('all archived runner/tool controls match baseline', all(row['matchesBaseline'] for row in control_rows))
    check('original repository Foundry config matches baseline', hashes['repository-foundry.toml'] == baseline['foundry.toml'])

    tools_before, tools_after = read('tools-before.json'), read('tools-after.json')
    installed = {row['path']: row['sha256'] for row in read('toolchain-bindings/installed-files.json')}
    installed_links = {row['path']: {key: row[key] for key in ['target', 'resolvedTarget']}
                       for row in read('toolchain-bindings/installed-symlinks.json')}
    check('recorded tools before/after and pinned file set identical', tools_before == tools_after and tools_before['files'] == installed)
    check('recorded tool symlink set matches pinned targets', tools_before['symlinks'] == installed_links)
    public_tool_rows = []
    for artifact in read('toolchain-bindings/public-artifacts.json')['artifacts']:
        for output in artifact['outputs']:
            path = '/mnt/c/Sinera/ATP/' + output['path']
            public_tool_rows.append({'path': path, 'sha256': output['sha256'], 'matchesInstalled': installed.get(path) == output['sha256']})
    check('recorded public binary outputs match installed tool bindings', all(row['matchesInstalled'] for row in public_tool_rows))
    witness = read('witnesses/report.json')
    for name, expected in witness['pinnedHalmosModules'].items():
        path = '/home/orina/.local/share/atp-halmos-v24/venv/lib/python3.12/site-packages/halmos/' + name
        check('recorded pinned Halmos module ' + name, installed.get(path) == expected)
    main_raw = HALMOS_MAIN.read_bytes()
    check('locally inspected Halmos result/signal implementation matches pin', digest(main_raw) == witness['pinnedHalmosModules']['__main__.py'])
    check('observer hash matches executed snapshot', witness['observerSha256'] == hashes['runner-source/source-proof-observer.py'])

    plain = re.sub(r'\x1b\[[0-9;]*m', '', files['raw-output.txt'].decode())
    verdicts = {}
    for line in plain.splitlines():
        match = re.match(r'\[(PASS|FAIL|TIMEOUT|ERROR)\] (check_\w+)\(', line)
        if match:
            check('unique raw verdict ' + match[2], match[2] not in verdicts)
            verdicts[match[2]] = {'rawVerdict': match[1], 'rawLineWithoutAnsi': line}
    check('exact raw verdict counts', Counter(row['rawVerdict'] for row in verdicts.values()) == Counter({'PASS': 9, 'TIMEOUT': 1}))
    witness_by_name = {signature.split('(')[0]: row for signature, row in witness['checks'].items()}
    outcomes = []
    witness_bindings = []
    for name in config['expectedChecks']:
        row = {'name': name, **verdicts.get(name, {'rawVerdict': 'NO_COMPLETED_VERDICT'})}
        row['normalModelSatObserved'] = witness_by_name.get(name, {}).get('satWitness', False)
        row['observedEndpoints'] = witness_by_name.get(name, {}).get('endpointCounts')
        if name not in verdicts:
            row['executionObservation'] = 'STARTED_BUT_INTERRUPTED' if name in witness_by_name else 'NOT_OBSERVED'
        outcomes.append(row)
    check('independent outcome derivation matches retained partial-outcomes', outcomes == read('partial-outcomes.json')['checks'])
    check('two-Atom started but lacks verdict; WrongEngine not observed',
          'check_TwoAtomSharedLiabilityIsolation' in witness_by_name and
          'check_TwoAtomSharedLiabilityIsolation' not in verdicts and
          'check_WrongEngineCannotSettle' not in witness_by_name and
          'check_WrongEngineCannotSettle' not in verdicts)
    for signature, row in witness['checks'].items():
        for attempt in row['queries']:
            original = files['witnesses/' + attempt['originalSmt']]
            original_text = original.decode()
            suffix = '\n(check-sat)\n'
            checks_ok = digest(original) == attempt['originalSha256'] and original_text.endswith(suffix)
            # All retained Vault witnesses report no arithmetic refinement; check exact bytes.
            checks_ok &= attempt['upstreamArithmeticRefinementChangedSmt'] is False
            expected_smt = '(set-option :produce-models true)\n' + original_text
            query_rows = []
            for kind in ['satisfiability', 'model']:
                query = attempt[kind]
                contents = {path: files['witnesses/' + path] for path in query['artifacts']}
                bound = all(digest(contents[path]) == value for path, value in query['artifacts'].items())
                smts = [raw.decode() for path, raw in contents.items() if path.endswith('.smt2')]
                stdouts = [raw.decode() for path, raw in contents.items() if path.endswith('.stdout.txt')]
                stderrs = [raw.decode() for path, raw in contents.items() if path.endswith('.stderr.txt')]
                exact = smts == [expected_smt + ('(get-model)\n' if kind == 'model' else '')]
                sat = (query['status'] == 'SAT' and query['exitCode'] == 0 and len(stdouts) == 1 and
                       stdouts[0].splitlines()[0].strip() == 'sat' and '(error' not in stdouts[0] and
                       len(stderrs) == 1 and not stderrs[0].strip())
                if kind == 'model':
                    sat &= query.get('withModel') is True and len(stdouts[0].splitlines()) > 1
                query_rows.append({'kind': kind, 'hashesMatch': bound, 'exactRecordedQuery': exact, 'rawSatOutputPresent': sat})
                checks_ok &= bound and exact and sat
            witness_bindings.append({'signature': signature, 'sourceBindingAndRawOutputsMatch': checks_ok, 'queries': query_rows})
    check('11 normal witness records/hash/query/output bindings match (not assertion proofs)',
          len(witness_bindings) == 11 and all(row['sourceBindingAndRawOutputsMatch'] for row in witness_bindings))

    work = archive('work-artifacts.tar.gz')
    work_rows = [{'path': name, 'sha256': digest(raw), 'bytes': len(raw)} for name, raw in sorted(work.items())]
    saved_queries = [row for row in work_rows if row['path'].startswith('tmp/')]
    query_counts = Counter('principalTimeout' if 'PrincipalAndThreeFeeLegsConserve' in row['path'] else
                           'twoAtomTimeout' if '-timeout/' in row['path'] else
                           'twoAtomError' if '-error/' in row['path'] else 'twoAtomPending' for row in saved_queries)
    check('retained unresolved assertion-query counts', query_counts == Counter(principalTimeout=11, twoAtomTimeout=2, twoAtomError=5, twoAtomPending=1))
    build_rows = []
    for name, raw in work.items():
        if '/build-info/' not in name or not name.endswith('.json'):
            continue
        build = json.loads(raw)
        settings, sources = build['input']['settings'], build['input']['sources']
        wrong = [path for path, entry in sources.items() if set(entry) != {'content'} or path not in captured or
                 entry['content'].encode() not in (captured[path], captured[path].replace(b'\r\n', b'\n'))]
        settings_match = (build['solcVersion'] == '0.8.24' and settings['optimizer'] == {'enabled': True, 'runs': 500}
                          and settings['viaIR'] is True and settings['evmVersion'] == 'cancun' and settings['libraries'] == {}
                          and settings['metadata'] == {'useLiteralContent': False, 'bytecodeHash': 'ipfs', 'appendCBOR': True})
        check('compiler input matches captured sources/settings ' + name, not wrong and settings_match and config['harness'] in sources, wrong)
        build_rows.append({'path': name, 'sha256': digest(raw), 'sourceCount': len(sources),
                           'contractCount': sum(len(group) for group in build['output']['contracts'].values()), 'settings': settings})
    check('one retained full compiler build-info', len(build_rows) == 1)
    status, result = read('worker-status.json'), read('result.json')
    check('whole-run failure retained', status['status'] == 'INCOMPLETE_OR_FAILED' and status['processExitCode'] == 124
          and status['wallTimeout'] is True and config['limits']['wallSeconds'] == 3600
          and result == {'exitcode': 143, 'test_results': {}} and read('host-status.json')['workerExitCode'] == 1)
    probe = read('preflight.json')
    probe_result = json.loads(probe['stdout'])
    check('recorded isolation preflight passed', probe['exitCode'] == 0 and probe_result['inputReadOnlyViaEROFS'] is True
          and probe_result['networkIsolated'] is True and probe_result['routes'] == [])
    after = {p.relative_to(RUN).as_posix(): digest(p.read_bytes()) for p in sorted(RUN.rglob('*')) if p.is_file()}
    check('every retained evidence file unchanged during review', after == hashes)
    check('inspected pinned Halmos source unchanged during review', digest(HALMOS_MAIN.read_bytes()) == digest(main_raw))
    report = {
        'schema': 'atp-v24-independent-vault-retained-run-review-v1',
        'reviewedAtUtc': datetime.now(timezone.utc).isoformat(), 'run': RUN.relative_to(ROOT).as_posix(),
        'reviewStatus': 'EVIDENCE_CONSISTENT_WITH_INCOMPLETE_RUN' if all(row['matches'] for row in checks) else 'REVIEW_MISMATCH',
        'wholeRunStatus': 'INCOMPLETE_OR_FAILED', 'wholeRunPass': False,
        'compilerInvocations': 0, 'solverInvocations': 0, 'retainedScriptsExecuted': 0,
        'checks': checks, 'outcomes': outcomes, 'witnessBindings': witness_bindings,
        'noCounterexampleClaim': 'No counterexample is printed in retained output; missing structured results and unresolved assertions prevent a claim of absence.',
        'rawCounterexampleMarkersPresent': bool(re.search(r'Counterexample|\[FAIL\]', plain, re.I)),
        'savedAssertionQueryCounts': dict(query_counts), 'savedAssertionQueries': saved_queries,
        'workArchiveMembers': work_rows, 'buildInfos': build_rows, 'archivedControls': control_rows,
        'recordedToolFileCount': len(installed), 'recordedToolSymlinkCount': len(installed_links),
        'publicToolOutputBindings': public_tool_rows, 'capturedFoundryConfig': captured['foundry.toml'].decode(),
        'evidenceHashesBefore': hashes, 'evidenceHashesAfter': after,
        'inspectedPinnedHalmosMain': {'path': HALMOS_MAIN.relative_to(ROOT).as_posix(), 'sha256': digest(main_raw)},
        'reviewerScriptSha256': digest(Path(__file__).read_bytes()),
        'limits': [
            'Nine PASS lines are raw partial results, not a completed accepted suite; full structured per-function TestResult objects are absent.',
            'Normal SAT witnesses are existential under the Halmos model and do not discharge assertion candidates or establish branch coverage.',
            'Tool comparisons validate retained before/after records against pinned manifests; they are not a fresh installed-tool execution or historical import attestation.',
            'This run predates fresh PYTHONPYCACHEPREFIX isolation; prior 183-cache code-equivalence evidence does not attest every historical import.',
            'No solver replay, source-proof rerun, deployed-bytecode proof or whole-protocol security/liveness claim is made.'
        ]}
    folder = HERE / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    output = folder / 'result.json'
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'review': str(output), 'sha256': digest(output.read_bytes()), 'status': report['reviewStatus'],
                      'mismatches': [row for row in checks if not row['matches']]}, indent=2))
    return 0 if all(row['matches'] for row in checks) else 1


if __name__ == '__main__':
    raise SystemExit(main())
