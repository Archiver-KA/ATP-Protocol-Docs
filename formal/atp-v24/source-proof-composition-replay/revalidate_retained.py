"""Revalidate one retained execution only. Never launches Forge, solc, EVM or solver."""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
import traceback
import types

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUN = HERE / 'runs/20260920T140932844062Z'
ORIGINAL_RESULT_SHA = 'ddf629ab642c5036f1e24940aac9c69773e0523ff55eb96f375b6c7b7237b20d'
ORIGINAL_STDOUT_SHA = '4bef57b0b6b80e34f3c6beaad47f99c8a2e0c31fafd12935de31f133a8e763d8'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def info(raw):
    return {'sha256': sha(raw), 'bytes': len(raw)}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def main():
    folder = HERE / 'revalidations' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    report = {'schema': 'atp-v24-retained-composition-artifact-revalidation-v1',
              'status': 'REVALIDATION_INCOMPLETE_OR_FAILED', 'retainedExecution': RUN.relative_to(ROOT).as_posix(),
              'originalResultSha256': ORIGINAL_RESULT_SHA, 'originalStatusPreserved': 'INCOMPLETE_OR_FAILED',
              'compilerInvocations': 0, 'evmInvocations': 0, 'solverInvocations': 0, 'toolVersionInvocations': 0,
              'changesHalmosDisposition': False, 'problems': [], 'checks': [],
              'limits': ['This supplements retained EVM execution; it is not a fresh EVM/compiler replay.',
                         'Exactly 25 finite cases; the fee-claim caller is fixed and arbitrary callers remain outside this concrete evidence.',
                         'No symbolic failure or counterexample is converted to PASS, and no deployed behavior is established.']}
    write(folder / 'result.json', report)
    original_before, tool_before, reviewer_before, current_sources = {}, {}, {}, {}
    try:
        runner_raw = (HERE / 'run_replay.py').read_bytes()
        validator = types.ModuleType('captured_replay_validator')
        validator.__file__ = str(HERE / 'run_replay.py')
        exec(compile(runner_raw, validator.__file__, 'exec'), validator.__dict__)
        reviewer_before = {name: info((HERE / name).read_bytes()) for name in ['run_replay.py', 'revalidate_retained.py', 'test_artifact_alias.py']}
        (folder / 'validator.py.snapshot').write_bytes(runner_raw)
        (folder / 'revalidator.py.snapshot').write_bytes(Path(__file__).read_bytes())
        original_before = {p.relative_to(RUN).as_posix(): info(p.read_bytes()) for p in validator.regular_tree(RUN)}
        result_raw = (RUN / 'result.json').read_bytes()
        need(sha(result_raw) == ORIGINAL_RESULT_SHA, 'Original failed result differs from immutable review pin')
        result = validator.load_json(result_raw)
        (folder / 'original-failed-result.json').write_bytes(result_raw)
        def load(name):
            return validator.load_json((RUN / name).read_bytes())
        def checked(name, condition):
            need(condition, name)
            report['checks'].append(name)
        checked('original failure and sole alias-schema reason retained', result['status'] == 'INCOMPLETE_OR_FAILED' and
                len(result['problems']) == 1 and 'Unexpected contract artifact schema' in result['problems'][0] and
                'console2.json' in result['problems'][0])
        checked('raw test output exact original SHA256', original_before['stdout.json']['sha256'] == ORIGINAL_STDOUT_SHA)
        checked('all original top-level evidence hashes/lengths match', all(original_before.get(name) == row for name, row in result['evidenceFiles'].items()))
        def archive(key):
            description = result[key]
            archive_raw = (RUN / description['file']).read_bytes()
            need(info(archive_raw) == {k: description[k] for k in ['sha256', 'bytes']}, 'Archive binding mismatch: ' + key)
            captured = {}
            with tarfile.open(fileobj=io.BytesIO(archive_raw), mode='r:gz') as tar:
                for entry in tar:
                    path = PurePosixPath(entry.name)
                    need(entry.isfile() and not path.is_absolute() and '..' not in path.parts and
                         entry.name not in captured and '\\' not in entry.name, 'Unsafe/duplicate archive entry')
                    captured[entry.name] = tar.extractfile(entry).read()
            rows = {row['path']: {k: row[k] for k in ['sha256', 'bytes']} for row in description['files']}
            need(len(rows) == len(description['files']) and rows == {name: info(raw) for name, raw in captured.items()}, 'Archive member binding mismatch: ' + key)
            report['checks'].append(key + ' compressed archive and every member match')
            return captured
        inputs, controls, artifacts = archive('inputArchive'), archive('controlArchive'), archive('compiledArtifactsArchive')
        original_repo = load('repo-before.json')
        checked('original repository before/after exactly equal', original_repo == load('repo-after.json') and result['changedInputs'] == [])
        merged = {name: raw for name, raw in inputs.items() if name not in ['.env', 'foundry.toml']}
        for name, raw in controls.items():
            need(name not in merged or merged[name] == raw, 'Conflicting archived source/control bytes')
            merged[name] = raw
        checked('every original repository source/control captured byte equals baseline', {name: info(raw) for name, raw in merged.items()} == original_repo)
        prefix = HERE.relative_to(ROOT).as_posix() + '/'
        candidate = validator.load_json(controls[prefix + 'runner-inputs.json'])
        pointer = validator.load_json(controls[prefix + 'preparation.json'])
        manifest_raw = controls[prefix + pointer['manifest']]
        checked('original preparation manifest hash', sha(manifest_raw) == pointer['manifestSha256'])
        manifest = validator.load_json(manifest_raw)
        checked('all original preparation binding records', all(info(merged[row['path']]) == {k: row[k] for k in ['sha256', 'bytes']} for row in manifest['bindingRecords']))
        checked('executed runner/helper snapshots match original archived controls',
                (RUN / 'runner.py.snapshot').read_bytes() == controls[prefix + 'run_replay.py'] and
                (RUN / 'windows_job.py.snapshot').read_bytes() == controls[prefix + 'windows_job.py'])
        expected_tests = [row['test'] + '()' for row in manifest['cases']]
        declared = [name + '()' for name in re.findall(r'function\s+(test_\w+)\s*\(\s*\)', inputs[validator.WRAPPER].decode())]
        checked('exact 25 unique wrapper names match original preparation', len(expected_tests) == len(set(expected_tests)) == 25 and expected_tests == declared)
        checked('frozen input manifest and generated config bind staged sources', load('staged-inputs.json') == {name: info(raw) for name, raw in inputs.items()} and inputs['.env'] == b'')
        original_runner = types.ModuleType('original_frozen_configuration')
        original_runner.__file__ = str(RUN / 'runner.py.snapshot')
        exec(compile(controls[prefix + 'run_replay.py'], original_runner.__file__, 'exec'), original_runner.__dict__)
        checked('generated configuration equals original runner calculation', inputs['foundry.toml'] == original_runner.frozen_config(candidate))
        workspace = RUN / 'workspace'
        checked('all retained workspace input bytes equal immutable input archive', all((workspace / name).read_bytes() == raw for name, raw in inputs.items()))
        workspace_artifacts = {p.relative_to(workspace).as_posix(): p.read_bytes() for directory in ['out', 'cache'] for p in validator.regular_tree(workspace / directory)}
        checked('entire retained compiled out/cache path set and bytes equal immutable archive', workspace_artifacts == artifacts)
        actual_sources = {p.relative_to(workspace).as_posix() for directory in ['src', 'lib'] for p in validator.regular_tree(workspace / directory)}
        checked('retained src/lib path set exact', actual_sources == {name for name in inputs if name.startswith(('src/', 'lib/'))})
        current_sources = {name: info((ROOT / name).read_bytes()) for name in inputs
                           if name.startswith(('src/', 'lib/')) or name in [validator.BASE, validator.WRAPPER, 'remappings.txt']}
        checked('current production/dependencies/harness/remappings still match executed snapshot', all(row == info(inputs[name]) for name, row in current_sources.items()))
        tools = load('tools-before.json')
        checked('original tool before/after bindings exact', tools == load('tools-after.json') and result['toolsUnchanged'] is True)
        for name in ['forge', 'solc']:
            tool_before[name] = {'path': tools[name]['path'], **info(Path(tools[name]['path']).read_bytes())}
            checked(name + ' retained and current binary match original pin', tools[name] == tool_before[name] and tools[name]['sha256'] == candidate[name]['sha256'] and Path(tools[name]['path']) == Path(candidate[name]['path']))
            version = (RUN / (name + '-version.stdout')).read_text(encoding='utf-8')
            checked(name + ' retained version output matches original pin', all(token in version for token in candidate[name]['versionTokens']))
        checked('retained version invocations completed successfully', len(load('version-executions.json')) == 2 and all(row['exitCode'] == 0 and row['timedOut'] is False for row in load('version-executions.json')))
        execution = load('execution.json')
        checked('original Forge execution exit and record agree', execution == result['execution'] and execution['exitCode'] == 0 and execution['timedOut'] is False)
        context = {'workspace': workspace, 'candidate': candidate, 'stagedInputs': load('staged-inputs.json'), 'expectedTests': expected_tests}
        tests = validator.validate_tests(context, RUN, execution)
        checked('all 25 raw concrete results match original recorded successes', tests == result['tests'] and result['expectedTests'] == expected_tests and result['expectedSuite'] == candidate['suite'])
        report['tests'] = tests
        report['compilerValidation'] = validator.validate_artifacts(context)
        report['status'] = 'RETAINED_CONCRETE_25_CASES_REVALIDATED'
        report['reason'] = 'Original Forge execution completed all 25 cases; strict supplemental artifact validation recognizes the compiler-bound source-only import alias.'
        report['currentExecutedSourceBindings'] = current_sources
    except Exception as error:
        report['problems'].append(repr(error))
        (folder / 'revalidation-error.txt').write_text(traceback.format_exc(), encoding='utf-8')
    finally:
        try:
            current = {p.relative_to(RUN).as_posix(): info(p.read_bytes()) for p in RUN.rglob('*') if p.is_file()}
            need(current == original_before, 'Original retained execution changed during supplemental review')
            tool_after = {name: {'path': row['path'], **info(Path(row['path']).read_bytes())} for name, row in tool_before.items()}
            need(tool_after == tool_before, 'Tool binary changed during supplemental review')
            reviewer_after = {name: info((HERE / name).read_bytes()) for name in reviewer_before}
            need(reviewer_after == reviewer_before, 'Supplemental validator changed during review')
            sources_after = {name: info((ROOT / name).read_bytes()) for name in current_sources}
            need(sources_after == current_sources, 'Current executed source/dependency bytes changed during review')
            report['originalEvidenceHashesBefore'], report['originalEvidenceHashesAfter'] = original_before, current
            report['currentToolHashesBefore'], report['currentToolHashesAfter'] = tool_before, tool_after
            report['supplementalCodeHashesBefore'], report['supplementalCodeHashesAfter'] = reviewer_before, reviewer_after
            report['currentExecutedSourceBindingsAfter'] = sources_after
            report['originalEvidenceUnchanged'] = True
        except Exception as error:
            report['status'] = 'REVALIDATION_INCOMPLETE_OR_FAILED'
            report['problems'].append(repr(error))
        if report['problems']:
            report['status'] = 'REVALIDATION_INCOMPLETE_OR_FAILED'
        report['finishedAtUtc'] = datetime.now(timezone.utc).isoformat()
        write(folder / 'result.json', report)
    print(json.dumps({'status': report['status'], 'result': str(folder / 'result.json'),
                      'sha256': sha((folder / 'result.json').read_bytes()), 'problems': report['problems']}, indent=2))
    return 0 if report['status'] == 'RETAINED_CONCRETE_25_CASES_REVALIDATED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
