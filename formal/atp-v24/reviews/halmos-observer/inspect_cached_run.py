"""Read-only independent archive and witness derivation check; no solver execution."""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    from halmos.sevm import SMTQuery
    from halmos.solve import refine
    run = (ROOT / sys.argv[1]).resolve()
    if not run.is_relative_to(ROOT / 'formal/atp-v24/toolchain/halmos/runs'):
        raise ValueError('Expected a retained Halmos run')
    bindings = {}
    def raw(path):
        value = path.read_bytes()
        bindings[str(path.relative_to(ROOT))] = sha(value)
        return value
    def read(name):
        return json.loads(raw(run / name))
    config = read('run-config.json')
    baseline = read('repo-bindings.json')
    manifest = read('input-manifest.json')
    archive_raw = raw(run / 'input.tar')
    archive_hash_matches = sha(archive_raw) == config['archiveSha256']
    captured = {}
    safe_archive = True
    with tarfile.open(run / 'input.tar') as archive:
        for item in archive.getmembers():
            if item.name in captured or Path(item.name).is_absolute() or '..' in Path(item.name).parts:
                safe_archive = False
            if item.isfile():
                captured[item.name] = archive.extractfile(item).read()
            elif not (item.isdir() and item.name in ('_empty_src', '_empty_script')):
                safe_archive = False
    actual_manifest = {key: sha(value) for key, value in captured.items()}
    captured_repo_mismatches = [key for key, digest in actual_manifest.items() if key != 'foundry.toml' and baseline.get(key) != digest]
    expected_repo = {key for key in baseline if key.endswith('.sol') or key == 'remappings.txt'}
    selected_names = sorted(re.findall(r'^\s*function\s+(check_\w+)\s*\(', captured[config['harness']].decode(), re.M))
    executed_runner_files = {}
    for name in ['source-proof-runner.py', 'source-proof-worker.py', 'source-proof-observer.py', 'source-proof-entry.sh']:
        digest = sha(raw(run / 'runner-source' / name))
        expected = baseline['formal/atp-v24/toolchain/halmos/' + name]
        executed_runner_files[name] = {'sha256': digest, 'matchesBaseline': digest == expected}
    runner = load(run / 'runner-source/source-proof-runner.py', 'retained_preparer')
    generated_config_matches = captured['foundry.toml'] == runner.frozen_config(config['harness'])
    worker = load(run / 'runner-source/source-proof-worker.py', 'retained_worker')
    result = read('result.json')
    worker_status = read('worker-status.json')
    raw(run / 'raw-output.txt')
    independently_validated = worker.validate_result(run / 'result.json', run / 'raw-output.txt', config, worker_status['processExitCode'])
    observer = read('witnesses/report.json')
    witness_checks = []
    for signature, row in observer['checks'].items():
        for attempt in row['queries']:
            original_path = run / 'witnesses' / attempt['originalSmt']
            if not original_path.resolve().is_relative_to(run / 'witnesses'):
                raise ValueError('Original witness path escapes run')
            original_raw = raw(original_path)
            original = original_raw.decode()
            suffix = '\n(check-sat)\n'
            if not original.endswith(suffix):
                raise ValueError('Original query wrapper differs')
            original_query = original[:-len(suffix)]
            refined = refine(SMTQuery(original_query, []))
            expected_smt = '(set-option :produce-models true)\n' + refined.smtlib + '\n(check-sat)\n'
            queries = {}
            for kind in ['satisfiability', 'model']:
                if kind not in attempt:
                    continue
                query = attempt[kind]
                artifacts = {}
                contents = {}
                for relative, digest in query['artifacts'].items():
                    path = run / 'witnesses' / relative
                    if not path.resolve().is_relative_to(run / 'witnesses'):
                        raise ValueError('Query artifact escapes run')
                    value = raw(path)
                    artifacts[relative] = sha(value) == digest
                    contents[relative] = value.decode()
                smts = [text for name, text in contents.items() if name.endswith('.smt2')]
                expected = expected_smt + ('(get-model)\n' if kind == 'model' else '')
                queries[kind] = {'status': query['status'], 'hashBindingsMatch': all(artifacts.values()),
                                 'exactPinnedRefinementOfOriginal': len(smts) == 1 and smts[0] == expected,
                                 'unrefinedEvmArithmeticRemaining': bool(re.search(r'\(declare-fun\s+f_evm_', refined.smtlib))}
            witness_checks.append({'signature': signature, 'pathIndex': attempt['pathIndex'],
                                   'originalHashMatches': sha(original_raw) == attempt['originalSha256'], 'queries': queries})
    before = dict(bindings)
    after = {name: sha((ROOT / name).read_bytes()) for name in bindings}
    folder = HERE / 'cached-run-reviews' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    report = {'scope': 'Read-only independent binding/derivation checks, not an independent symbolic replay',
              'run': str(run.relative_to(ROOT)), 'archiveHashMatches': archive_hash_matches,
              'archiveMembersSafe': safe_archive, 'archiveMatchesManifest': actual_manifest == manifest,
              'archiveRepositorySourceSetMatches': set(captured) - {'foundry.toml'} == expected_repo,
              'capturedRepositoryHashMismatches': captured_repo_mismatches,
              'expectedChecksMatchCapturedHarness': selected_names == config['expectedChecks'],
              'generatedFoundryConfigMatchesCapturedRunner': generated_config_matches,
              'executedRunnerFiles': executed_runner_files,
              'recordedWorkerStatus': worker_status['status'], 'independentAssertionDisposition': independently_validated,
              'witnessQueries': witness_checks, 'bindingsBefore': before, 'bindingsAfter': after,
              'bindingsUnchanged': before == after,
              'reviewRunner': {'path': str(Path(__file__).relative_to(ROOT)), 'sha256': sha(Path(__file__).read_bytes())}}
    report['allBindingAndDerivationChecksMatch'] = all([
        archive_hash_matches, safe_archive, actual_manifest == manifest,
        set(captured) - {'foundry.toml'} == expected_repo, not captured_repo_mismatches,
        selected_names == config['expectedChecks'], generated_config_matches,
        all(x['matchesBaseline'] for x in executed_runner_files.values()), before == after,
        all(x['originalHashMatches'] and all(q['hashBindingsMatch'] and q['exactPinnedRefinementOfOriginal'] and not q['unrefinedEvmArithmeticRemaining'] for q in x['queries'].values()) for x in witness_checks)])
    output = folder / 'result.json'
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'review': str(output), 'sha256': sha(output.read_bytes()),
                      'allBindingAndDerivationChecksMatch': report['allBindingAndDerivationChecksMatch'],
                      'observedRunDisposition': worker_status['status'],
                      'independentAssertionStatus': independently_validated['status'],
                      'normalQueriesInspected': len(witness_checks)}, indent=2))
    return 0 if report['allBindingAndDerivationChecksMatch'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
