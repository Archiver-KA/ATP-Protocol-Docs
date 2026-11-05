"""Read-only syntax/pin/parser/selection checks for both modes; no tool executable is launched."""
import ast
import copy
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
path = HERE / 'run_wallet_tests.py'
ast.parse(path.read_text())
runner = runpy.run_path(str(path), run_name='wallet_runner_read_only_validation')
reports = []
valid_by_mode = {}
for include_script, expected_count, expected_suite_count in ((False, 12, 1), (True, 20, 2)):
    suites = runner['expected_suites'](include_script)
    valid = {suite: {'test_results': {name: {'status': 'Success'} for name in names}}
             for suite, names in suites.items()}
    valid_by_mode[include_script] = valid
    assert len(suites) == expected_suite_count
    assert len(runner['validate_results'](valid, include_script)) == expected_count
    cases = [{}, [], None, {**valid, 'other.sol:Other': {'test_results': {}}}]
    for suite, names in suites.items():
        missing_suite = copy.deepcopy(valid)
        missing_suite.pop(suite)
        cases.append(missing_suite)
        wrong_suite = copy.deepcopy(valid)
        wrong_suite['wrong.sol:Wrong'] = wrong_suite.pop(suite)
        cases.append(wrong_suite)
        broken_suite = copy.deepcopy(valid)
        broken_suite[suite] = None
        cases.append(broken_suite)
        missing = copy.deepcopy(valid)
        missing[suite]['test_results'].pop(next(iter(names)))
        cases.append(missing)
        for status in ('Skipped', 'Failure'):
            bad = copy.deepcopy(valid)
            bad[suite]['test_results'][next(iter(names))]['status'] = status
            cases.append(bad)
        extra = copy.deepcopy(valid)
        extra[suite]['test_results']['test_Unexpected()'] = {'status': 'Success'}
        cases.append(extra)
        malformed_row = copy.deepcopy(valid)
        malformed_row[suite]['test_results'][next(iter(names))] = None
        cases.append(malformed_row)
    if include_script:
        swapped = copy.deepcopy(valid)
        suite1, suite2 = suites
        swapped[suite1], swapped[suite2] = swapped[suite2], swapped[suite1]
        cases.append(swapped)
    for case in cases:
        try:
            runner['validate_results'](case, include_script)
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid Forge result was accepted')
    selected = runner['selected_sources'](include_script)
    targets = runner['artifact_targets'](include_script)
    assert len(selected) == (4 if include_script else 2)
    assert len(targets) == (4 if include_script else 2)
    assert set(selected) == (set(runner['PINS']) if include_script else {runner['WALLET'], runner['TEST']})
    assert {source.removeprefix('support/') for _, source in targets} == set(selected)
    command = runner['forge_command']('forge-test-fixture.exe', Path('read-only-command-fixture'), include_script)
    assert command[1] == 'test'
    assert command[command.index('--threads') + 1] == '1'
    assert '--offline' in command and '--json' in command
    assert not {'--private-key', '--broadcast', '--fork-url', '--rpc-url', '--account'}.intersection(command)
    assert command[command.index('--match-path') + 1] == (
        'support/*.t.sol' if include_script else 'support/' + runner['TEST'])
    assert command[command.index('--match-contract') + 1] == (
        '^(BscTestnetAuthorityWalletTest|DeployBscTestnetAuthorityWalletsTest)$'
        if include_script else '^BscTestnetAuthorityWalletTest$')
    sources, tools = runner['preflight'](include_script)
    reports.append({'includeDeploymentScript': include_script, 'expectedSuiteCount': len(suites),
                    'expectedTestCount': expected_count, 'sourceFiles': len(sources),
                    'selectedSources': list(selected), 'artifactTargets': targets,
                    'rejectedInvalidResultShapes': len(cases)})
for include_script in (False, True):
    try:
        runner['validate_results'](valid_by_mode[not include_script], include_script)
    except ValueError:
        pass
    else:
        raise AssertionError('Results from the other mode were accepted')
for raw in ('{"key":1,"key":2}', 'not-json', '{'):
    try:
        runner['parse_json'](raw)
    except ValueError:
        pass
    else:
        raise AssertionError('Malformed or duplicate-key JSON was accepted')
print(json.dumps({'status': 'READ_ONLY_RUNNER_CHECKS_PASS', 'modes': reports,
                  'crossModeResultsRejected': 2, 'rejectedMalformedOrDuplicateJson': 3,
                  'toolFileHashes': tools, 'compilerInvocations': 0, 'testInvocations': 0,
                  'networkOperations': 0, 'realKeySigningOperations': 0, 'broadcastOperations': 0}))
