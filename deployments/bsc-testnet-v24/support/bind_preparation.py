"""Hash testnet support preparation only; never compiles, signs, connects or deploys."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def entry(path):
    data = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}


test_path = HERE / 'BscTestnetAuthorityWallet.t.sol'
tests = re.findall(r'^\s*function\s+(test_\w+)\(', test_path.read_text(), re.M)
assert len(tests) == 12 and len(set(tests)) == 12
support = [HERE / name for name in ('BscTestnetAuthorityWallet.sol', 'BscTestnetAuthorityWallet.t.sol',
                                   'README.md', 'bind_preparation.py')]
dependencies = [ROOT / name for name in (
    'lib/openzeppelin-contracts/contracts/interfaces/IERC1271.sol',
    'lib/openzeppelin-contracts/contracts/utils/cryptography/ECDSA.sol',
    'lib/openzeppelin-contracts/contracts/utils/cryptography/SignatureChecker.sol',
    'lib/forge-std/src/Test.sol', 'foundry.toml', 'remappings.txt',
)]
record = {
    'schema': 'atp-bsc-testnet-authority-support-preparation-v1',
    'createdAtUtc': datetime.now(timezone.utc).isoformat(),
    'status': 'PREPARED_NOT_COMPILED_OR_TESTED', 'designation': 'NOT_FOR_PRODUCTION',
    'constructorChainIdGuard': 97, 'deploymentOwner': None, 'deployedAddress': None,
    'compilerInvocations': 0, 'testInvocations': 0, 'signingOperations': 0,
    'networkOperations': 0, 'deploymentTransactions': 0,
    'tests': [{'name': name, 'status': 'NOT_RUN'} for name in tests],
    'supportFiles': [entry(path) for path in support],
    'selectedDependencies': [entry(path) for path in dependencies],
    'remaining': ['review', 'isolated compilation and tests', 'artifact/compiler binding',
                  'owner/controller choice', 'explicit testnet deployment configuration and scheduling'],
}
(HERE / 'preparation.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'status': record['status'], 'tests': len(tests), 'compilerInvocations': 0,
                  'signingOperations': 0, 'networkOperations': 0, 'deploymentTransactions': 0}))
