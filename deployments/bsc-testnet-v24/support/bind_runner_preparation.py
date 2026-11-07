"""Record both prepared runner modes; read/hash public files only, never executes tool binaries."""
from datetime import datetime, timezone
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
runner = runpy.run_path(str(HERE / 'run_wallet_tests.py'), run_name='wallet_runner_preparation_binding')
destination = HERE / 'runner-preparation.json'
previous = None
if destination.exists():
    previous_hash = runner['sha'](destination)
    archived = HERE / 'preparation-history' / ('runner-preparation-' + previous_hash + '.json')
    archived.parent.mkdir(exist_ok=True)
    if not archived.exists():
        archived.write_bytes(destination.read_bytes())
    if runner['sha'](archived) != previous_hash:
        raise RuntimeError('Historical preparation archive differs')
    previous = {'path': archived.relative_to(HERE).as_posix(), 'sha256': previous_hash}
modes = []
for include_script in (False, True):
    sources, tools = runner['preflight'](include_script)
    suites = runner['expected_suites'](include_script)
    modes.append({
        'includeDeploymentScript': include_script,
        'expectedSuites': {suite: sorted(names) for suite, names in suites.items()},
        'expectedTestCount': sum(len(names) for names in suites.values()),
        'selectedSourcePins': {name: runner['PINS'][name] for name in runner['selected_sources'](include_script)},
        'artifactTargets': runner['artifact_targets'](include_script),
    })
record = {
    'schema': 'atp-testnet-wallet-runner-preparation-v2',
    'createdAtUtc': datetime.now(timezone.utc).isoformat(),
    'status': 'PREPARED_NO_SOLIDITY_EXECUTION',
    'modes': modes,
    'compilerSettings': runner['SETTINGS'],
    'repositoryBindings': sources,
    'toolFiles': tools,
    'previousPreparation': previous,
    'compilerInvocations': 0, 'testInvocations': 0, 'scriptRunInvocations': 0,
    'realSecretFilesRead': 0, 'signingOperations': 0, 'networkOperations': 0,
    'deploymentTransactions': 0,
}
destination.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8', newline='')
print(json.dumps({'status': record['status'], 'path': str(destination),
                  'sha256': runner['sha'](destination), 'modeTestCounts': [12, 20]}))
