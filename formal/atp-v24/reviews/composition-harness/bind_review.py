"""Bind a manual preexecution review to exact preparation inputs; no compilation."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    prepared = ROOT / 'formal/atp-v24/source-proof-composition/preparation.json'
    preparation_raw = prepared.read_bytes()
    preparation = json.loads(preparation_raw)
    records = []
    for group in ['harnessAndDocs', 'productionSources', 'selectedDependenciesAndRepoConfig']:
        for item in preparation[group]:
            path = ROOT / item['path']
            raw = path.read_bytes()
            records.append({'path': item['path'], 'sha256': sha(raw), 'bytes': len(raw),
                            'matchesPreparation': sha(raw) == item['sha256'] and len(raw) == item['bytes']})
    harness_path = ROOT / preparation['harnessAndDocs'][0]['path']
    harness = harness_path.read_text()
    declarations = re.findall(r'function\s+(check_\w+)\s*\(', harness)
    report = {'scope': 'Manual preexecution source/interface review; not compiled or proved',
              'createdAtUtc': datetime.now(timezone.utc).isoformat(),
              'preparation': {'path': str(prepared.relative_to(ROOT)), 'sha256': sha(preparation_raw)},
              'inputs': records, 'allRecordedInputsMatchPreparation': all(x['matchesPreparation'] for x in records),
              'sourceCount': len(preparation['productionSources']),
              'predicates': declarations,
              'predicateListMatchesPreparation': declarations == [x['name'] for x in preparation['predicates']],
              'finiteScenarioCounts': {'check_FirstFinalityBSOrAward': 2,
                  'check_SecondPayoutRollbackAndSamePackageRetry': 2,
                  'check_FailedFeeClaimIndependentOfFinality': 2,
                  'check_MixedRoutesCloseExactlyAtTn': 6,
                  'check_AwardEligibilityAndEndpointsAtTf': 9,
                  'check_StrictExpiryAndFreshPackage': 4},
              'scenarioCountLimitation': '25 route/time/endpoint cases; fee-claim caller remains a symbolic ABI address, not enumerated by this count.',
              'execution': {'solidityCompilerInvocations': 0, 'solverInvocations': 0, 'contractExecutions': 0},
              'reviewFinding': 'No blocking source/interface or premise defect identified; per-function SAT does not establish feasibility of every finite scenario.',
              'runnerSha256': sha(Path(__file__).read_bytes())}
    report['sourcePathsMatchPreparation'] = sorted(x['path'] for x in preparation['productionSources']) == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src').rglob('*.sol'))
    report['inputsUnchangedDuringBinding'] = all(sha((ROOT / x['path']).read_bytes()) == x['sha256'] for x in records) and prepared.read_bytes() == preparation_raw
    folder = HERE / 'bindings' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    output = folder / 'result.json'
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'result': str(output), 'sha256': sha(output.read_bytes()),
                      'allInputsMatch': report['allRecordedInputsMatchPreparation'],
                      'inputsUnchanged': report['inputsUnchangedDuringBinding']}, indent=2))


if __name__ == '__main__':
    main()
