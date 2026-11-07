"""Read/hash public preparation files only; never invokes Forge or reads environment/key files."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PINS = {
    'BscTestnetAuthorityWallet.sol': '39bb1e7dc3955ed9d842ab00c53e5287547f7f3b61e5695b59f1bf13aa19fe8b',
    'BscTestnetAuthorityWallet.t.sol': '8ce2e0eb80dfd48163b57536fff2ba5d6b0b150448fb36bd21f1cfeb6ad87fbd',
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


for filename, expected in PINS.items():
    if sha(HERE / filename) != expected:
        raise RuntimeError('Original reviewed wallet/test12 changed: ' + filename)
script = HERE / 'DeployBscTestnetAuthorityWallets.s.sol'
test = HERE / 'DeployBscTestnetAuthorityWallets.t.sol'
script_text = script.read_text(encoding='utf-8')
test_text = test.read_text(encoding='utf-8')
tests = re.findall(r'function\s+(test_\w+)\(\)', test_text)
if len(tests) != 8 or len(set(tests)) != 8:
    raise RuntimeError('Expected eight distinct parameterless local tests')
if len(re.findall(r'\bnew\s+BscTestnetAuthorityWallet\s*\(', script_text)) != 3:
    raise RuntimeError('Expected exactly three wallet creation expressions')
if 'vm.startBroadcast(privateKey)' not in script_text or 'vm.envUint("DEPLOYER_PRIVATE_KEY")' not in script_text:
    raise RuntimeError('Expected explicit production-compatible key environment interface')
paths = [HERE / name for name in (
    *PINS, script.name, test.name, 'DEPLOYMENT_SCRIPT.md', Path(__file__).name,
)]
paths += [ROOT / 'foundry.toml', ROOT / 'remappings.txt', ROOT / 'script/DeployATP.s.sol']
paths += list((ROOT / 'lib').rglob('*.sol'))
record = {
    'schema': 'atp-three-testnet-authority-wallet-script-preparation-v1',
    'status': 'PREPARED_NOT_COMPILED_TESTED_SIMULATED_OR_BROADCAST',
    'atUtc': datetime.now(timezone.utc).isoformat(),
    'sourceHashes': {path.relative_to(ROOT).as_posix(): sha(path) for path in sorted(set(paths))},
    'originalWalletAndTest12PinsUnchanged': True,
    'entryPoint': 'DeployBscTestnetAuthorityWallets.run()',
    'requiredEnvironmentVariableNames': [
        'EXPECTED_CHAIN_ID', 'EXPECTED_DEPLOYER', 'ATP_TESTNET_AUTHORITY_OWNER', 'DEPLOYER_PRIVATE_KEY',
    ],
    'selectedPublicContext': {
        'chainId': 97,
        'owner': '0x282Be18838D7079C215F49749a9606d77e00888b',
        'expectedBroadcaster': '0x181900C2a330207f8F2b1659D08bb589a474A17F',
        'ownerControlCount': 1, 'createdContractCount': 3,
    },
    'returnedFields': ['sineraApprovalAuthority', 'sineraExecutionAuthority', 'caseAuthority'],
    'tests': [{'name': name + '()', 'status': 'NOT_RUN'} for name in tests],
    'staticPreparationChecks': {
        'distinctParameterlessTestNames': 8, 'walletCreationExpressions': 3,
        'solidityCompilationOrSemanticValidation': False,
    },
    'realSecretFilesRead': 0, 'privateKeysRead': 0, 'compilerInvocations': 0,
    'testInvocations': 0, 'simulations': 0, 'networkOperations': 0,
    'signingOperations': 0, 'broadcastTransactions': 0,
}
path = HERE / 'deployment-script-preparation.json'
path.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8', newline='')
print(json.dumps({'path': str(path), 'sha256': sha(path), 'status': record['status']}))
