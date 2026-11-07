"""Bind prepared files and read-only checks; invokes no compiler/test/prover."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
runner = runpy.run_path(str(HERE / 'run_replay.py'), run_name='vault_replay_preparation_binding')
sources, tools = runner['preflight']()
record = {
    'schema': 'atp-vault-concrete-replay-preparation-v1',
    'status': 'PREPARED_NOT_COMPILED_OR_EXECUTED',
    'atUtc': datetime.now(timezone.utc).isoformat(),
    'sourceHashes': sources,
    'toolFiles': tools,
    'caseReview': runner['verify_cases'](),
    'expectedSuite': runner['SUITE'],
    'expectedTests': sorted(runner['EXPECTED_TESTS']),
    'compilerSettings': runner['SETTINGS'],
    'compilerInvocations': 0, 'testInvocations': 0, 'proofInvocations': 0,
    'networkOperations': 0, 'signingOperations': 0, 'deploymentTransactions': 0,
    'commandWhenCoordinatorReservesSerialSlot': [
        'python', '-B', 'formal/atp-v24/source-proof-vault-replay/run_replay.py',
        '--execute', '--confirm-serial-slot', '--timeout-seconds', '1200',
    ],
}
path = HERE / 'runner-preparation.json'
path.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8', newline='')
print(json.dumps({'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                  'status': record['status']}))
