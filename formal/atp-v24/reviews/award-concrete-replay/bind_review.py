"""Bind a read-only replay review, without importing/running the replay runner."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
EXPECTED_ORIGINAL = '531268db6a1144c62e5950f6c555bb0cce77c4ca44d3a187cab912cdc9b81bbc'
PATHS = (
    'formal/atp-v24/source-proof-award/ArbitrationAwardAuthoritySourceProof.t.sol',
    'formal/atp-v24/source-proof-award/preparation.json',
    'formal/atp-v24/reviews/award-harness/inputs.json',
    'formal/atp-v24/source-proof-award-replay/ArbitrationAwardAuthorityConcreteReplay.t.sol',
    'formal/atp-v24/source-proof-award-replay/run_replay.py',
    'formal/atp-v24/source-proof-award-replay/README.md',
    'src/resolution/ArbitrationAwardAuthority.sol',
    'lib/openzeppelin-contracts/contracts/utils/cryptography/SignatureChecker.sol',
    'foundry.toml', 'remappings.txt',
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


original = PATHS[0]
inputs = {name: digest(ROOT / name) for name in PATHS}
assert inputs[original] == EXPECTED_ORIGINAL
prepared = json.loads((ROOT / PATHS[1]).read_text())
assert next(row['sha256'] for row in prepared['files'] if row['path'] == original) == EXPECTED_ORIGINAL
prior = json.loads((ROOT / PATHS[2]).read_text())
assert prior['repositoryInputs'][original]['sha256'] == EXPECTED_ORIGINAL
record = {
    'schema': 'atp-v24-award-concrete-replay-review-v1',
    'createdAtUtc': datetime.now(timezone.utc).isoformat(),
    'status': 'PRE_EXECUTION_READ_ONLY_REVIEW',
    'compilerInvocations': 0, 'testInvocations': 0, 'proofInvocations': 0,
    'executionResultsReviewed': False, 'originalHarnessMatchesPriorBindings': True,
    'sourceInspectionFindings': [],
    'scopeCaution': 'Three concrete fixtures, not complete reconstruction of the original SMT assignment',
    'inputs': inputs,
    'reviewSha256': digest(HERE / 'REVIEW.md'),
    'bindingScriptSha256': digest(Path(__file__)),
}
assert inputs == {name: digest(ROOT / name) for name in PATHS}
(HERE / 'review-binding.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'status': record['status'], 'originalHarnessMatchesPriorBindings': True,
                  'reviewSha256': record['reviewSha256']}))
