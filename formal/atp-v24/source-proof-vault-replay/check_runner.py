"""Read-only case/syntax/pin/result-parser checks; no compiler or external executable."""
import ast
import copy
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
path = HERE / 'run_replay.py'
ast.parse(path.read_text())
runner = runpy.run_path(str(path), run_name='vault_replay_read_only_validation')
suite = runner['SUITE']
names = runner['EXPECTED_TESTS']
valid = {suite: {'test_results': {name: {'status': 'Success'} for name in names}}}
assert len(runner['validate_results'](valid)) == 43
cases = []
missing = copy.deepcopy(valid)
missing[suite]['test_results'].pop(next(iter(names)))
cases.append(missing)
for status in ('Skipped', 'Failure'):
    bad = copy.deepcopy(valid)
    bad[suite]['test_results'][next(iter(names))]['status'] = status
    cases.append(bad)
extra = copy.deepcopy(valid)
extra[suite]['test_results']['test_Unexpected()'] = {'status': 'Success'}
cases.extend((extra, {'wrong.sol:Wrong': valid[suite]},
              {**valid, 'other.sol:Other': {'test_results': {}}}, {}, [], None, {suite: None}))
for case in cases:
    try:
        runner['validate_results'](case)
    except ValueError:
        pass
    else:
        raise AssertionError('Invalid Forge result was accepted')
for raw in ('{"key":1,"key":2}', 'not-json', '{'):
    try:
        runner['parse_json'](raw)
    except ValueError:
        pass
    else:
        raise AssertionError('Malformed or duplicate-key JSON was accepted')
case_review = runner['verify_cases']()
sources, tools = runner['preflight']()
print(json.dumps({'status': 'READ_ONLY_RUNNER_CHECKS_PASS', 'expectedTestCount': len(names),
                  'caseReview': case_review, 'acceptedValidResult': True,
                  'rejectedInvalidResultShapes': len(cases),
                  'rejectedMalformedOrDuplicateJson': 3, 'sourceFiles': len(sources),
                  'toolFileHashes': tools, 'compilerInvocations': 0, 'testInvocations': 0,
                  'networkOperations': 0, 'realKeySigningOperations': 0, 'broadcastOperations': 0}))
