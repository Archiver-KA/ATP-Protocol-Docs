"""Bind only the unexecuted 25-case companion. No runner/compiler/prover is invoked."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HARNESS = HERE / 'DisputeCompositionV24ConcreteReplay.t.sol'
BASE = ROOT / 'formal/atp-v24/source-proof-composition/DisputeCompositionV24SourceProof.t.sol'
BASE_SHA = '4d9b9100468105a91bfc8472b6f726dccde3dfcdfe9c7cd2375d726cc1bae328'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def cases():
    rows = []
    def add(name, predicate, args):
        rows.append({'test': 'test_' + name, 'predicate': 'check_' + predicate,
                     'arguments': args, 'status': 'NOT_RUN'})
    for award, label in [('false', 'BuyerSellerFirst'), ('true', 'AwardFirst')]:
        add('FirstFinality_' + label, 'FirstFinalityBSOrAward', [award])
    for award, label in [('false', 'BuyerSeller'), ('true', 'Award')]:
        add('SecondPayoutRollback_' + label, 'SecondPayoutRollbackAndSamePackageRetry', [award])
    for award, label in [('false', 'BuyerSeller'), ('true', 'Award')]:
        add('FailedFeeClaim_' + label + '_FixedKeeper', 'FailedFeeClaimIndependentOfFinality', [award, 'KEEPER'])
    for seller, label in [('false', 'SineraBuyer'), ('true', 'SineraSeller')]:
        for boundary, time in enumerate(['BeforeTn', 'AtTn', 'AfterTn']):
            add('MixedRoute_' + label + '_' + time, 'MixedRoutesCloseExactlyAtTn', [seller, str(boundary)])
    for boundary, time in enumerate(['BeforeTf', 'AtTf', 'AfterTf']):
        for endpoint, label in enumerate(['Refund', 'Split', 'Release']):
            add('Award_' + time + '_' + label, 'AwardEligibilityAndEndpointsAtTf', [str(boundary), str(endpoint)])
    for award, label in [('false', 'BuyerSeller'), ('true', 'Award')]:
        for expired, time in [('false', 'BeforeExpiry'), ('true', 'AtExpiry')]:
            add('Expiry_' + label + '_' + time, 'StrictExpiryAndFreshPackage', [award, expired])
    return rows


def main():
    inherited_preparation = BASE.with_name('preparation.json')
    original_manifest_raw = inherited_preparation.read_bytes()
    original_manifest = json.loads(original_manifest_raw)
    inherited_files = original_manifest['harnessAndDocs'] + original_manifest['productionSources'] + original_manifest['selectedDependenciesAndRepoConfig']
    paths = {HARNESS, HERE / 'README.md', HERE / 'run_replay.py', HERE / 'windows_job.py',
             HERE / 'runner-inputs.json', HERE / 'revalidate_retained.py', HERE / 'test_artifact_alias.py',
             Path(__file__).resolve(), inherited_preparation,
             *(ROOT / item['path'] for item in inherited_files)}
    raw = {path: path.read_bytes() for path in sorted(paths)}
    need(digest(raw[BASE]) == BASE_SHA, 'Inherited harness changed; independent re-review required')
    for item in inherited_files:
        captured = raw[ROOT / item['path']]
        need(digest(captured) == item['sha256'] and len(captured) == item['bytes'], 'Inherited preparation binding changed: ' + item['path'])
    source = raw[HARNESS].decode('utf-8')
    expected = cases()
    need(len(expected) == 25, 'Expected 25 finite cases')
    declarations = re.findall(r'function\s+(\w+)\s*\(([^)]*)\)\s+public\s*\{([^{}]*)\}', source)
    need(len(declarations) == 25 and len(re.findall(r'\bfunction\b', source)) == 25, 'Expected exactly 25 wrapper declarations')
    need('contract DisputeCompositionV24ConcreteReplay is DisputeCompositionV24SourceProof' in source, 'Unexpected inheritance')
    need('address private constant KEEPER = address(0xC1A1);' in source, 'Unexpected keeper')
    for declaration, case in zip(declarations, expected):
        name, parameters, body = declaration
        need(name == case['test'] and not parameters.strip(), 'Wrapper name/order/arity mismatch')
        actual_body = re.sub(r'\s+', '', body)
        expected_body = case['predicate'] + '(' + ','.join(case['arguments']) + ');'
        need(actual_body == expected_body, 'Wrapper contains changed or extra logic: ' + name)
    source_paths = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src').rglob('*.sol'))
    need(source_paths == sorted(x['path'] for x in original_manifest['productionSources']), 'Production source set differs')
    for path, content in raw.items():
        need(path.read_bytes() == content, 'Input changed during preparation: ' + str(path))
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder = HERE / 'preparations' / stamp
    folder.mkdir(parents=True, exist_ok=False)
    records = [{'path': path.relative_to(ROOT).as_posix(), 'sha256': digest(content), 'bytes': len(content)} for path, content in raw.items()]
    manifest = {'schema': 'atp-v24-concrete-composition-companion-preparation-v1',
                'createdAtUtc': datetime.now(timezone.utc).isoformat(), 'status': 'PREPARED_NOT_COMPILED_OR_EXECUTED',
                'contract': 'DisputeCompositionV24ConcreteReplay', 'testCount': 25, 'cases': expected,
                'scope': '25 concrete finite scenarios inherited unchanged; fixed keeper only for fee claims',
                'arbitraryClaimCallerProvedByConcreteCompanion': False,
                'changesHalmosDisposition': False,
                'compilerInvocations': 0, 'testInvocations': 0, 'proofInvocations': 0,
                'inheritedHarnessSha256': BASE_SHA,
                'inheritedPreparationSha256': digest(original_manifest_raw),
                'bindingRecords': records, 'sourceCount': len(source_paths),
                'allCapturedBytesMatchPreparation': True, 'inputsUnchangedDuringPreparation': True,
                'checks': ['exact 25 unique zero-argument wrappers', 'one unchanged inherited predicate call per wrapper',
                           'all finite selector combinations present', 'base harness source pin unchanged',
                           'inherited source/dependency/configuration bindings unchanged'],
                'remaining': ['independent wrapper/runner review', 'compiler/typecheck', 'full frozen transitive build inputs at execution',
                              'scheduled 25-test execution', 'per-test results and fresh fixture evidence']}
    output = folder / 'manifest.json'
    output.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    pointer = {'schema': manifest['schema'], 'status': manifest['status'], 'manifest': output.relative_to(HERE).as_posix(),
               'manifestSha256': digest(output.read_bytes()), 'testCount': 25,
               'compilerInvocations': 0, 'testInvocations': 0, 'proofInvocations': 0}
    (HERE / 'preparation.json').write_text(json.dumps(pointer, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(pointer, indent=2))


if __name__ == '__main__':
    main()
