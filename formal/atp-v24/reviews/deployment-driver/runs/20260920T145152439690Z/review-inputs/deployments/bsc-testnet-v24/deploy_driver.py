"""BSC97 deployment coordinator. Default is public preparation, never broadcast.

Only explicit simulate/broadcast reads the two selected legacy credentials. Raw process
output and Foundry artifacts stay under ignored .audit-tools; public exports are rebuilt
from typed, allowlisted fields. No resume, automatic broadcast retry, or unpause exists.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import tomllib
import urllib.parse

import verify_deployment as base

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / '.audit-tools/testnet-deployment-v24'
SECRETS = ROOT / '.audit-tools/testnet-secrets/legacy-test-wallets.env'
IDENTITY = HERE / 'test-identity-plan.json'
SOLC = Path('C:/Users/proje/AppData/Roaming/svm/0.8.24/solc-0.8.24')
OWNER = '0x282be18838d7079c215f49749a9606d77e00888b'
BROADCASTER = '0x181900c2a330207f8f2b1659d08bb589a474a17f'
TARGETS = {
    'helpers': 'deployments/bsc-testnet-v24/support/DeployBscTestnetAuthorityWallets.s.sol:DeployBscTestnetAuthorityWallets',
    'protocol': 'script/DeployATP.s.sol:DeployATP',
}
SUPPORT = ('deployments/bsc-testnet-v24/support/BscTestnetAuthorityWallet.sol',
           TARGETS['helpers'].split(':')[0])
CREATES = ('SIN', 'IntentValidator', 'ProtocolConfigRegistry', 'AtomCore', 'EscrowVault',
           'SettlementFeePolicy', 'AssetRegistry', 'DelegationManager', 'ArbitrationAwardAuthority',
           'ArbitrationCaseManager', 'SettlementEngine', 'TimeExecutor', 'ATPMetadataRegistry',
           'ATPReceipt', 'SessionExecutorFactory')
SETTINGS = {'solc_version': '0.8.24', 'optimizer': True, 'optimizer_runs': 500,
            'via_ir': True, 'evm_version': 'cancun', 'bytecode_hash': 'ipfs', 'cbor_metadata': True}
ENV_ALLOW = {'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA',
             'PROGRAMDATA', 'COMSPEC', 'HOMEDRIVE', 'HOMEPATH', 'NUMBER_OF_PROCESSORS',
             'PROCESSOR_ARCHITECTURE'}
IDENTITY_INPUTS = {
    'ATP_ADMIN': 'admin', 'ATP_GOVERNANCE': 'governance', 'ATP_PAUSER': 'pauser',
    'ATP_ISSUER': 'issuer', 'ATP_EMERGENCY': 'emergency', 'SIN_INITIAL_HOLDER': 'sinInitialHolder',
    'ATP_COMPANY_TREASURY': 'companyTreasury', 'ATP_ECOSYSTEM_TREASURY': 'ecosystemTreasury',
    'ATP_DISPUTE_FEE_TREASURY': 'disputeFeeTreasury', 'EXPECTED_DEPLOYER': 'broadcaster',
    'SIN_INITIAL_SUPPLY': 'sinInitialSupplySmallestUnits',
}


class Stop(Exception):
    """Only fixed public check descriptions may be used as messages."""


def sha(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def stamp() -> str:
    return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')


def contained(path: Path, root: Path) -> Path:
    path = path.absolute()
    if not path.resolve().is_relative_to(root.resolve()):
        raise Stop('Path is outside its permitted workspace.')
    for item in (path, *path.parents):
        if item.is_symlink() or (hasattr(item, 'is_junction') and item.is_junction()):
            raise Stop('Symlink or junction is not permitted.')
        if item == root.absolute():
            break
    return path


def write_new(path: Path, value: object) -> None:
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def child_environment() -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key.upper() in ENV_ALLOW}
    env.update({'PYTHON_DOTENV_DISABLED': '1', 'NO_COLOR': '1', 'FOUNDRY_PROFILE': 'default'})
    return env


def check_context() -> None:
    if os.name != 'nt':
        raise Stop('This prepared deployment driver supports native Windows tools only.')
    if any((folder / '.env').exists() for folder in {ROOT, *ROOT.parents, PRIVATE, *PRIVATE.parents}):
        raise Stop('Repository dotenv is present; unbound configuration is refused.')
    for folder in {Path.home(), Path(os.environ.get('USERPROFILE', str(Path.home())))}:
        if (folder / '.foundry/foundry.toml').exists():
            raise Stop('Global Foundry configuration is present; unbound overrides are refused.')
    settings = tomllib.loads((ROOT / 'foundry.toml').read_text())
    if {key: settings['profile']['default'].get(key) for key in SETTINGS} != SETTINGS:
        raise Stop('Compiler profile differs from the reviewed v2.4 settings.')
    if settings.get('rpc_endpoints', {}).get('bsc_testnet') != '${BSC_TESTNET_RPC_URL}':
        raise Stop('The expected RPC alias is missing or changed.')
    ignore = (ROOT / '.gitignore').read_text().splitlines()
    if '.audit-tools/' not in ignore or any(line.lstrip().startswith('!') for line in ignore):
        raise Stop('The exact private-directory ignore rule is missing or has unreviewed exceptions.')
    if (ROOT / '.git').exists():
        git = shutil.which('git')
        if not git or subprocess.run([git, '-C', str(ROOT), 'check-ignore', '--quiet',
                                      '.audit-tools/testnet-deployment-v24/probe'],
                                     capture_output=True, timeout=20).returncode:
            raise Stop('Private output directory is not ignored by Git.')
    contained(PRIVATE, ROOT / '.audit-tools')


def identity() -> dict:
    value = base.load_json(IDENTITY)
    if value.get('chainId') != 97 or value.get('protocolVersion') != '2.4.0':
        raise Stop('Identity plan is not ATP v2.4 on chain97.')
    if (value.get('authorityWalletOwner', '').lower() != OWNER
            or value.get('rootSeller', '').lower() != OWNER
            or value.get('broadcaster', '').lower() != BROADCASTER):
        raise Stop('Identity plan differs from the selected Seller and delegate.')
    if any(value.get(key, '').lower() != OWNER for key in IDENTITY_INPUTS.values()
           if key not in ('broadcaster', 'sinInitialSupplySmallestUnits')):
        raise Stop('Selected test authorities or recipients changed.')
    return value


def public_document(path: Path | None, strict: bool = False) -> tuple[dict | None, dict | None]:
    if path is None:
        if strict:
            raise Stop('Resolved protocol public inputs are required.')
        return None, None
    path = contained(path, HERE)
    if path.parent != HERE or path.suffix != '.json':
        raise Stop('Select a top-level public input JSON, never a secret file.')
    doc = base.load_json(path)
    expected = set(base.ADDRESS_INPUTS) | {'EXPECTED_CHAIN_ID', 'SIN_INITIAL_SUPPLY'}
    if (set(doc) != {'schemaVersion', 'protocolVersion', 'inputs', 'externalContracts'}
            or doc.get('schemaVersion') != 1 or doc.get('protocolVersion') != '2.4.0'
            or not isinstance(doc.get('inputs'), dict) or set(doc['inputs']) != expected
            or doc['inputs'].get('EXPECTED_CHAIN_ID') != '97'
            or not isinstance(doc.get('externalContracts'), dict)
            or set(doc['externalContracts']) != set(base.EXTERNAL_CONTRACTS)):
        raise Stop('Public input schema is invalid.')
    for key in base.ADDRESS_INPUTS:
        if doc['inputs'][key] is not None and not base.address(doc['inputs'][key]):
            raise Stop('Public address field is invalid.')
    supply = doc['inputs']['SIN_INITIAL_SUPPLY']
    if supply is not None and (not isinstance(supply, str) or not supply.isascii()
                               or not supply.isdecimal() or not 0 < int(supply) < 2**256):
        raise Stop('Public supply is invalid.')
    for name, spec in doc['externalContracts'].items():
        fields = {'runtimeKeccak256', 'decimals'} if name in ('ATP_USDT', 'ATP_USDC') else {'runtimeKeccak256'}
        if not isinstance(spec, dict) or set(spec) != fields:
            raise Stop('External contract schema is invalid.')
        if spec['runtimeKeccak256'] is not None and not base.hash32(spec['runtimeKeccak256']):
            raise Stop('External runtime hash is invalid.')
        if 'decimals' in spec and spec['decimals'] is not None and (type(spec['decimals']) is not int or not 0 <= spec['decimals'] <= 255):
            raise Stop('Token decimals are invalid.')
    chosen = identity()
    for field, identity_field in IDENTITY_INPUTS.items():
        supplied = doc['inputs'][field]
        if supplied is not None and supplied.lower() != chosen[identity_field].lower():
            raise Stop('Public input differs from the selected test identity plan.')
    try:
        normalized = base.validate_inputs(doc)
    except base.VerificationError:
        if strict:
            raise Stop('Protocol inputs are unresolved or fail existing deployment validators.') from None
        return doc, None
    if any(normalized[a] != normalized[m] for a, m in zip(base.CONTRACT_AUTHORITIES, base.MEMBERS)):
        raise Stop('The three selected authority contracts must also occupy the three award seats.')
    return doc, normalized


def repository_paths(inputs: Path | None) -> list[Path]:
    paths = [ROOT / 'foundry.toml', ROOT / 'remappings.txt', ROOT / '.gitignore', IDENTITY, Path(__file__),
             Path(base.__file__), ROOT / 'script/DeployATP.s.sol', *(ROOT / p for p in SUPPORT)]
    paths += [p for folder in ('src', 'lib') for p in (ROOT / folder).rglob('*.sol')]
    if inputs:
        paths.append(inputs)
    return sorted(set(contained(p, ROOT) for p in paths))


def inventory(directory: Path) -> dict[str, str]:
    result = {}
    for path in sorted(directory.rglob('*')):
        contained(path, directory)
        if path.is_file():
            result[path.relative_to(directory).as_posix()] = sha(path)
    return result


def frozen_config(compiler: str) -> str:
    return f'''[profile.default]
src = "_empty_src"
test = "_empty_test"
script = "_empty_script"
out = "../out"
cache_path = "../cache"
broadcast = "../broadcast"
libs = ["lib"]
solc = "{Path(compiler).as_posix()}"
offline = true
ffi = false
fs_permissions = []
optimizer = true
optimizer_runs = 500
via_ir = true
evm_version = "cancun"
bytecode_hash = "ipfs"
cbor_metadata = true
build_info = true
auto_detect_remappings = false
[rpc_endpoints]
bsc_testnet = "${{BSC_TESTNET_RPC_URL}}"
'''


def prepare(stage: str, inputs_path: Path | None) -> Path:
    check_context()
    chosen = identity()
    if stage == 'helpers' and inputs_path:
        raise Stop('Helper stage uses the identity plan, not protocol public inputs.')
    document, normalized = public_document(inputs_path)
    paths = repository_paths(inputs_path)
    before = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    data = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in paths}
    if {p: hashlib.sha256(value).hexdigest() for p, value in data.items()} != before:
        raise Stop('Source changed during capture.')
    run_id = stamp() + '-' + stage
    run = contained(PRIVATE / run_id, PRIVATE)
    run.mkdir(parents=True)
    source = run / 'input'
    source.mkdir()
    for relative, content in data.items():
        if relative.endswith('.sol') or relative == 'remappings.txt':
            target = source / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
    for name in ('_empty_src', '_empty_test', '_empty_script'):
        (source / name).mkdir()
    (run / 'tools').mkdir()
    tools = {}
    for name, located in (('forge', shutil.which('forge')), ('cast', shutil.which('cast')), ('solc', str(SOLC))):
        if not located or not Path(located).is_file() or Path(located).is_symlink():
            raise Stop('A required local deployment tool is unavailable.')
        original = Path(located).resolve()
        pinned = sha(original)
        target = run / 'tools' / (name + '.exe')
        shutil.copyfile(original, target)
        if sha(target) != pinned or sha(original) != pinned:
            raise Stop('Tool changed during staging.')
        tools[name] = {'original': str(original), 'staged': str(target), 'sha256': pinned}
    (source / 'foundry.toml').write_text(frozen_config(tools['solc']['staged']), encoding='utf-8')
    if {p.relative_to(ROOT).as_posix(): sha(p) for p in paths} != before:
        raise Stop('Source changed after capture.')
    plan = {'schemaVersion': 1, 'stage': stage, 'runId': run_id, 'chainId': 97,
            'broadcaster': BROADCASTER, 'owner': OWNER, 'target': TARGETS[stage],
            'identity': chosen, 'publicDocument': document, 'inputsReady': stage == 'helpers' or normalized is not None,
            'publicInputsPath': inputs_path.relative_to(ROOT).as_posix() if inputs_path else None,
            'repositoryBindings': before, 'inputManifest': inventory(source), 'tools': tools,
            'python': {'path': sys.executable, 'sha256': sha(Path(sys.executable))},
            'compilerSettings': SETTINGS, 'status': 'PREPARED_NO_SECRET_READ_OR_NETWORK',
            'runtimeDependencyLimit': 'Signer derivation additionally trusts the existing local eth_account dependency installation; no package is installed by this driver.'}
    write_new(run / 'plan.json', plan)
    return run


def validate_plan(run: Path) -> dict:
    check_context()
    run = contained(run, PRIVATE)
    plan = base.load_json(run / 'plan.json')
    if (run.parent != PRIVATE or run.name != plan.get('runId')
            or plan.get('stage') not in TARGETS or plan.get('target') != TARGETS[plan['stage']]
            or plan.get('chainId') != 97 or plan.get('broadcaster') != BROADCASTER
            or plan.get('owner') != OWNER):
        raise Stop('Prepared stage identity is invalid.')
    inputs_path = prepared_inputs_path(plan)
    current = repository_paths(inputs_path)
    if {p.relative_to(ROOT).as_posix(): sha(p) for p in current} != plan['repositoryBindings']:
        raise Stop('Repository sources, public inputs or driver changed after preparation.')
    if inventory(run / 'input') != plan['inputManifest']:
        raise Stop('Frozen staged source/config changed.')
    expected_sources = {name: value for name, value in plan['repositoryBindings'].items()
                        if name.endswith('.sol') or name == 'remappings.txt'}
    actual_sources = {name: value for name, value in plan['inputManifest'].items() if name != 'foundry.toml'}
    if actual_sources != expected_sources:
        raise Stop('Staged Solidity/remappings do not match the captured repository baseline.')
    if set(plan['tools']) != {'forge', 'cast', 'solc'}:
        raise Stop('Unexpected tool set.')
    for name, tool in plan['tools'].items():
        original = Path(SOLC if name == 'solc' else shutil.which(name) or '/missing').resolve()
        if Path(tool['original']) != original or Path(tool['staged']) != run / 'tools' / (name + '.exe'):
            raise Stop('Tool paths differ from the prepared native tool locations.')
        if sha(contained(Path(tool['staged']), run / 'tools')) != tool['sha256'] or sha(Path(tool['original'])) != tool['sha256']:
            raise Stop('Bound tool changed.')
    if (run / 'input/foundry.toml').read_text() != frozen_config(plan['tools']['solc']['staged']):
        raise Stop('Staged Foundry configuration differs from the fixed deployment profile.')
    if sha(Path(sys.executable)) != plan['python']['sha256']:
        raise Stop('Use the same prepared Python interpreter.')
    if not plan['inputsReady']:
        raise Stop('This stage was prepared with unresolved inputs; prepare a new resolved stage.')
    if plan['identity'] != identity():
        raise Stop('Prepared identity does not match its bound public source.')
    if plan['stage'] == 'protocol':
        document, _ = public_document(inputs_path, strict=True)
        if document != plan['publicDocument']:
            raise Stop('Prepared public inputs do not match their bound public source.')
    elif plan['publicDocument'] is not None or plan['publicInputsPath'] is not None:
        raise Stop('Unexpected protocol inputs in helper stage.')
    return plan


def prepared_inputs_path(plan: dict) -> Path | None:
    """Reject plan-controlled paths before any repository file is read or hashed."""
    value = plan.get('publicInputsPath')
    if plan['stage'] == 'helpers':
        if value is not None:
            raise Stop('Unexpected protocol input path in helper stage.')
        return None
    if not isinstance(value, str) or not value:
        raise Stop('Protocol stage requires a relative public input JSON path.')
    relative = Path(value)
    if (relative.is_absolute() or relative.drive or relative.as_posix() != value
            or any(part in ('.', '..') for part in relative.parts)):
        raise Stop('Protocol public input path is not a canonical relative path.')
    path = contained(ROOT / relative, HERE)
    if path.parent != HERE or path.suffix != '.json' or ':' in path.name:
        raise Stop('Select a top-level public input JSON, never a secret file.')
    return path


def selected_credentials(lines) -> tuple[str, str]:
    selected = {}
    allowed = {'SMOKE_AI_DELEGATE_PRIVATE_KEY', 'BSC_TESTNET_RPC_URL'}
    for line in lines:
        match = re.match(r'^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$', line)
        if not match or match[1] not in allowed:
            continue
        if match[1] in selected:
            raise Stop('Selected runtime credential is duplicated.')
        value = match[2]
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        selected[match[1]] = value
    key = selected.get('SMOKE_AI_DELEGATE_PRIVATE_KEY', '')
    url = selected.get('BSC_TESTNET_RPC_URL', '')
    parsed = urllib.parse.urlsplit(url)
    if (not re.fullmatch(r'(?:0x)?[0-9a-fA-F]{64}', key) or parsed.scheme not in ('http', 'https')
            or not parsed.netloc or any(ord(c) < 32 for c in url)):
        raise Stop('Selected runtime credentials are absent or invalid.')
    return '0x' + key.removeprefix('0x'), url


def credentials() -> tuple[str, str]:
    try:
        with contained(SECRETS, ROOT / '.audit-tools/testnet-secrets').open(encoding='utf-8-sig') as source:
            return selected_credentials(source)
    except Exception:
        raise Stop('Selected runtime credentials could not be loaded.') from None


def derive_broadcaster(key: str) -> str:
    try:
        from eth_account import Account
        result = Account.from_key(key).address.lower()
    except Exception:
        raise Stop('Local eth_account signer derivation failed; use the prepared existing environment.') from None
    if result != BROADCASTER:
        raise Stop('Selected signer does not derive the expected delegate address.')
    return result


class ReadRpc(base.Rpc):
    ALLOWED = base.Rpc.ALLOWED | {'eth_gasPrice', 'eth_getTransactionReceipt', 'eth_getTransactionByHash'}

    def __init__(self, url: str):
        self._url, self.calls = url, 0


@contextmanager
def encoders(plan: dict):
    original = base.cast

    def local(*args):
        if not args or args[0] not in ('calldata', 'abi-encode', 'keccak'):
            raise Stop('Nonlocal cast operation refused.')
        process = subprocess.run([plan['tools']['cast']['staged'], *args], capture_output=True,
                                 text=True, timeout=20, env=child_environment())
        if process.returncode:
            raise Stop('Pinned local encoder failed.')
        return process.stdout.strip().lower()
    base.cast = local
    try:
        yield
    finally:
        base.cast = original


def uint(value) -> int:
    if type(value) is int and 0 <= value < 2**256:
        return value
    if isinstance(value, str) and re.fullmatch(r'0x[0-9a-fA-F]+|[0-9]+', value):
        parsed = int(value, 16 if value.startswith('0x') else 10)
        if parsed < 2**256:
            return parsed
    raise Stop('Invalid public numeric field.')


def preflight(plan: dict, rpc: ReadRpc) -> dict:
    if uint(rpc.get('eth_chainId', [])) != 97:
        raise Stop('RPC chain is not BSC testnet97.')
    block = rpc.get('eth_getBlockByNumber', ['latest', False])
    if not base.hash32(block.get('hash')):
        raise Stop('Invalid pinned block identity.')
    nonce = uint(rpc.get('eth_getTransactionCount', [BROADCASTER, 'latest']))
    pending = uint(rpc.get('eth_getTransactionCount', [BROADCASTER, 'pending']))
    balance = uint(rpc.get('eth_getBalance', [BROADCASTER, 'latest']))
    price = uint(rpc.get('eth_gasPrice', []))
    if nonce != pending or balance == 0 or price == 0:
        raise Stop('Pending transactions or insufficient broadcaster balance/gas quote.')
    if rpc.get('eth_getCode', [BROADCASTER, block['number']]) != '0x':
        raise Stop('The selected broadcaster is not an ordinary EOA.')
    with encoders(plan):
        checks = base.Checks(rpc, block)
        if plan['stage'] == 'helpers':
            checks.equal('ownerIsEOA', rpc.get('eth_getCode', [OWNER, block['number']]), '0x')
        else:
            document = plan['publicDocument']
            values = base.validate_inputs(document)
            base.external_preflight(checks, values, document)
            for field in base.CONTRACT_AUTHORITIES:
                checks.call(field + '.owner', values[field], 'owner()', 'address', OWNER)
                checks.call(field + '.chain', values[field], 'BSC_TESTNET_CHAIN_ID()', 'uint', 97)
        checks.equal('pinnedBlockCanonical', rpc.get('eth_getBlockByNumber', [block['number'], False])['hash'], block['hash'])
        if any(not row['pass'] for row in checks.rows):
            raise Stop('External contract/owner/pinned-block preflight failed.')
    return {'blockNumber': uint(block['number']), 'blockHash': block['hash'].lower(),
            'nonce': nonce, 'balanceWei': str(balance), 'gasPriceWei': str(price)}


def forge_command(plan: dict, input_dir: Path, gas_price: int, broadcast: bool) -> list[str]:
    command = [plan['tools']['forge']['staged'], 'script', plan['target'], '--root', str(input_dir),
               '--config-path', str(input_dir / 'foundry.toml'), '--rpc-url', 'bsc_testnet',
               '--sender', BROADCASTER, '--legacy', '--slow', '--offline', '--no-storage-caching', '--threads', '1',
               '--with-gas-price', str(gas_price), '--timeout', '120', '--color', 'never', '-vvv']
    return command + (['--broadcast'] if broadcast else [])


def export_guard(value: object, key: str, url: str) -> None:
    text = json.dumps(value, sort_keys=True).lower()
    for secret in (key, key.removeprefix('0x'), url, url.encode().hex()):
        if secret and secret.lower() in text:
            raise Stop('Public export contained a runtime credential; export refused.')


def transactions(artifact: dict, plan: dict, nonce: int, gas_price: int) -> list[dict]:
    if uint(artifact.get('chain')) != 97 or not isinstance(artifact.get('transactions'), list):
        raise Stop('Missing chain97 Foundry transaction artifact.')
    rows, created = [], []
    for offset, entry in enumerate(artifact['transactions']):
        tx = entry.get('transaction', {})
        kind = entry.get('transactionType')
        name, target = entry.get('contractName'), entry.get('contractAddress')
        data = tx.get('input', tx.get('data'))
        if (kind not in ('CREATE', 'CALL') or tx.get('from', '').lower() != BROADCASTER
                or uint(tx.get('nonce')) != nonce + offset or uint(tx.get('value', '0x0')) != 0
                or uint(tx.get('chainId')) != 97 or uint(tx.get('gas')) == 0
                or uint(tx.get('gasPrice', gas_price)) != gas_price
                or not isinstance(data, str) or not re.fullmatch(r'0x(?:[0-9a-fA-F]{2})+', data)
                or not base.address(target)):
            raise Stop('Foundry transaction violates the reviewed public transaction boundary.')
        target = target.lower()
        if kind == 'CREATE':
            expected = 'BscTestnetAuthorityWallet' if plan['stage'] == 'helpers' else CREATES[len(created)] if len(created) < len(CREATES) else None
            if name != expected or tx.get('to') is not None or target in created:
                raise Stop('Unexpected creation identity/order.')
            if plan['stage'] == 'helpers' and not data.lower().endswith(OWNER[2:].zfill(64)):
                raise Stop('Helper constructor owner differs from selected Seller.')
            created.append(target)
        elif plan['stage'] == 'helpers' or tx.get('to', '').lower() not in created or target != tx['to'].lower():
            raise Stop('Unexpected non-creation or external call target.')
        row = {'kind': kind, 'contract': name if name in set(CREATES) | {'BscTestnetAuthorityWallet'} else None,
               'address': target, 'from': BROADCASTER, 'to': tx.get('to'), 'nonce': nonce + offset,
               'gasLimit': uint(tx['gas']), 'gasPriceWei': str(gas_price), 'valueWei': '0',
               'input': data.lower()}
        txhash = entry.get('hash')
        if txhash is not None:
            if not base.hash32(txhash):
                raise Stop('Invalid transaction hash.')
            row['hash'] = txhash.lower()
        rows.append(row)
    if len(created) != (3 if plan['stage'] == 'helpers' else 15) or not rows:
        raise Stop('Expected exactly3 helper CREATEs or15 outer protocol CREATEs (16 modules).')
    return rows


def transaction_body(rows: list[dict]) -> list[dict]:
    return [{key: value for key, value in row.items() if key != 'hash'} for row in rows]


def review_gate(simulation: dict, plan_sha: str, fresh: dict) -> None:
    if simulation.get('status') != 'SIMULATION_READY_FOR_REVIEW' or simulation.get('planSHA256') != plan_sha:
        raise Stop('Matching successful simulation is required.')
    old = simulation['preflight']
    if fresh['nonce'] != old['nonce']:
        raise Stop('Broadcaster nonce changed since reviewed simulation; do not resume.')
    if int(fresh['gasPriceWei']) > int(old['gasPriceWei']):
        raise Stop('Current gas quote exceeds reviewed simulation price; resimulate and review.')
    budget = sum(row['gasLimit'] * int(row['gasPriceWei']) for row in simulation['transactions'])
    if int(fresh['balanceWei']) < budget:
        raise Stop('Current balance does not cover reviewed transaction gas limits.')


def checked_block(rpc: ReadRpc, tag: str) -> dict:
    block = rpc.get('eth_getBlockByNumber', [tag, False])
    number = uint(block.get('number'))
    if not base.hash32(block.get('hash')) or (tag.startswith('0x') and number != uint(tag)):
        raise Stop('RPC block identity is invalid or differs from the requested height.')
    return block


def confirmed_receipts(rpc: ReadRpc, rows: list[dict], timeout: int = 600) -> list[dict]:
    deadline = time.monotonic() + timeout
    while True:
        receipts = []
        complete = True
        for row in rows:
            if not base.hash32(row.get('hash')):
                raise Stop('Broadcast transaction hash missing; manual reconciliation required.')
            try:
                receipt = rpc.get('eth_getTransactionReceipt', [row['hash']])
            except base.VerificationError:
                complete = False
                break
            if (not {'from', 'to', 'contractAddress'} <= set(receipt)
                    or uint(receipt.get('status')) != 1
                    or receipt.get('transactionHash', '').lower() != row['hash']
                    or receipt.get('from', '').lower() != BROADCASTER
                    or (receipt.get('to') or '').lower() != (row['to'] or '').lower()
                    or (row['kind'] == 'CALL' and receipt.get('contractAddress') is not None)):
                raise Stop('A broadcast receipt failed; no retry or resume is permitted.')
            tx = rpc.get('eth_getTransactionByHash', [row['hash']])
            if (tx.get('hash', '').lower() != row['hash']
                    or not base.hash32(tx.get('blockHash')) or not base.hash32(receipt.get('blockHash'))
                    or tx['blockHash'].lower() != receipt['blockHash'].lower()
                    or uint(tx.get('blockNumber')) != uint(receipt.get('blockNumber'))
                    or uint(tx.get('transactionIndex')) != uint(receipt.get('transactionIndex'))
                    or tx.get('from', '').lower() != BROADCASTER or uint(tx.get('nonce')) != row['nonce']
                    or uint(tx.get('chainId')) != 97 or uint(tx.get('value')) != 0
                    or uint(tx.get('gasPrice')) != int(row['gasPriceWei'])
                    or uint(tx.get('gas')) != row['gasLimit']
                    or tx.get('input', '').lower() != row['input']
                    or (tx.get('to') or '').lower() != (row['to'] or '').lower()
                    or (row['kind'] == 'CREATE' and receipt.get('contractAddress', '').lower() != row['address'])):
                raise Stop('Mined transaction differs from the reviewed body.')
            block_number = uint(receipt['blockNumber'])
            block = checked_block(rpc, hex(block_number))
            index = uint(receipt['transactionIndex'])
            if (block['hash'].lower() != receipt['blockHash'].lower()
                    or not isinstance(block.get('transactions'), list) or index >= len(block['transactions'])
                    or block['transactions'][index].lower() != row['hash']
                    or uint(receipt['gasUsed']) > row['gasLimit']
                    or uint(receipt['effectiveGasPrice']) != uint(tx['gasPrice'])):
                raise Stop('Receipt block is no longer canonical.')
            receipts.append({'transactionHash': row['hash'], 'blockNumber': block_number,
                             'blockHash': block['hash'].lower(), 'status': 1,
                             'gasUsed': uint(receipt['gasUsed']),
                             'effectiveGasPriceWei': str(uint(receipt['effectiveGasPrice'])),
                             'contractAddress': row['address'] if row['kind'] == 'CREATE' else None})
        finalized = checked_block(rpc, 'finalized')
        if complete and uint(finalized['number']) >= max(r['blockNumber'] for r in receipts):
            if checked_block(rpc, finalized['number'])['hash'].lower() != finalized['hash'].lower():
                raise Stop('Finalized block identity is not canonical.')
            if any(checked_block(rpc, hex(row['blockNumber']))['hash'].lower() != row['blockHash'] for row in receipts):
                raise Stop('Receipt block changed before finality acceptance.')
            if uint(rpc.get('eth_chainId', [])) != 97:
                raise Stop('Chain changed during receipt confirmation.')
            return receipts
        if time.monotonic() >= deadline:
            raise Stop('Receipt finality incomplete; manual reconciliation required, never blind retry.')
        time.sleep(3)


def run_forge(command: list[str], input_dir: Path, env: dict, log_path: Path) -> None:
    with log_path.open('x', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=input_dir, env=env, stdout=log,
                                   stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
        try:
            code = process.wait(timeout=1800)
        except BaseException:
            killer = Path(os.environ.get('SYSTEMROOT', 'C:/Windows')) / 'System32/taskkill.exe'
            subprocess.run([str(killer), '/PID', str(process.pid), '/T', '/F'], capture_output=True,
                           env=child_environment(), timeout=30, check=False)
            raise Stop('Forge process did not finish; private artifacts require manual reconciliation.') from None
    if code:
        raise Stop('Forge failed; inspect private evidence and reconcile before any new stage.')


def foundry_artifact(attempt: Path, plan: dict, simulated: bool) -> dict:
    path = attempt / 'broadcast' / Path(plan['target'].split(':')[0]).name / '97'
    if simulated:
        path /= 'dry-run'
    return base.load_json(contained(path / 'run-latest.json', attempt))


def execute(run: Path, mode: str, simulation_path: Path | None, review_sha: str | None) -> Path:
    plan = validate_plan(run)
    plan_sha = sha(run / 'plan.json')
    simulation = None
    if mode == 'broadcast':
        if (PRIVATE / 'active-broadcast.json').exists():
            raise Stop('A prior broadcast is unresolved; manual reconciliation is required.')
        if simulation_path is None or not re.fullmatch(r'[0-9a-fA-F]{64}', review_sha or ''):
            raise Stop('Broadcast requires an explicit reviewed simulation SHA256.')
        simulation_path = contained(simulation_path, HERE / 'driver-evidence')
        if sha(simulation_path) != review_sha.lower():
            raise Stop('Reviewed simulation hash differs.')
        simulation = base.load_json(simulation_path)
        attempt_id = simulation.get('attemptId', '')
        if not re.fullmatch(r'\d{8}T\d{12}Z-simulate', attempt_id):
            raise Stop('Simulation attempt identity is invalid.')
        saved = base.load_json(run / 'attempts' / attempt_id / 'success.json')
        if saved != {'publicEvidenceSHA256': review_sha.lower(), 'planSHA256': plan_sha}:
            raise Stop('No matching private successful simulation record.')
        if (run / 'broadcast-attempted.json').exists():
            raise Stop('This stage already attempted broadcast; reconcile manually, never retry.')
    key, url = credentials()
    derive_broadcaster(key)
    rpc = ReadRpc(url)
    fresh = preflight(plan, rpc)
    if simulation:
        review_gate(simulation, plan_sha, fresh)
    gas_price = int(simulation['preflight']['gasPriceWei'] if simulation else fresh['gasPriceWei'])
    attempt_id = stamp() + '-' + mode
    attempt = run / 'attempts' / attempt_id
    attempt.mkdir(parents=True)
    shutil.copytree(run / 'input', attempt / 'input')
    if inventory(attempt / 'input') != plan['inputManifest']:
        raise Stop('Attempt input copy differs from the frozen snapshot.')
    env = child_environment()
    env.update({'BSC_TESTNET_RPC_URL': url, 'DEPLOYER_PRIVATE_KEY': key,
                'EXPECTED_CHAIN_ID': '97', 'EXPECTED_DEPLOYER': BROADCASTER})
    if plan['stage'] == 'helpers':
        env['ATP_TESTNET_AUTHORITY_OWNER'] = OWNER
    else:
        env.update(base.validate_inputs(plan['publicDocument']))
    command = forge_command(plan, attempt / 'input', gas_price, mode == 'broadcast')
    write_new(attempt / 'command.json', {'command': command, 'mode': mode, 'planSHA256': plan_sha,
                                        'preflight': fresh, 'environmentValuesRecorded': False})
    validate_plan(run)
    if mode == 'broadcast':
        # Re-simulate immediately and compare before any send. The earlier public simulation
        # is the human-reviewed reference; this second dry run does not approve changed bodies.
        resimulation = forge_command(plan, attempt / 'input', gas_price, False)
        write_new(attempt / 'resimulation-command.json', {'command': resimulation})
        run_forge(resimulation, attempt / 'input', env, attempt / 'resimulation-output.txt')
        observed = transactions(foundry_artifact(attempt, plan, True), plan, fresh['nonce'], gas_price)
        if transaction_body(observed) != transaction_body(simulation['transactions']):
            raise Stop('Fresh simulation differs from reviewed bodies; broadcast refused.')
        validate_plan(run)
        if inventory(attempt / 'input') != plan['inputManifest']:
            raise Stop('Attempt inputs changed during fresh simulation.')
        fresh = preflight(plan, rpc)
        review_gate(simulation, plan_sha, fresh)
        write_new(PRIVATE / 'active-broadcast.json', {'runId': plan['runId'], 'attemptId': attempt_id,
                                                     'status': 'RECONCILE_IF_NOT_COMPLETED'})
        # Exclusive persistent marker is written before the first possible send, including failures.
        write_new(run / 'broadcast-attempted.json', {'attemptId': attempt_id, 'simulationSHA256': review_sha,
                                                    'status': 'DO_NOT_AUTOMATICALLY_RETRY'})
    try:
        run_forge(command, attempt / 'input', env, attempt / 'raw-output.txt')
    finally:
        env.clear()
    validate_plan(run)
    if inventory(attempt / 'input') != plan['inputManifest']:
        raise Stop('Frozen attempt inputs changed during execution.')
    artifact = foundry_artifact(attempt, plan, mode == 'simulate')
    rows = transactions(artifact, plan, fresh['nonce'], gas_price)
    if simulation and transaction_body(rows) != transaction_body(simulation['transactions']):
        raise Stop('Broadcast output differs from reviewed transaction sequence; reconcile immediately.')
    budget = sum(row['gasLimit'] * gas_price for row in rows)
    if int(fresh['balanceWei']) < budget:
        raise Stop('Observed gas budget exceeds preflight balance.')
    public = {'schemaVersion': 1, 'protocolVersion': '2.4.0', 'chainId': 97,
              'stage': plan['stage'], 'runId': plan['runId'], 'attemptId': attempt_id,
              'planSHA256': plan_sha, 'broadcaster': BROADCASTER, 'owner': OWNER,
              'preflight': fresh, 'transactions': rows, 'maximumGasCostWei': str(budget),
              'sourceBindingsSHA256': digest(plan['repositoryBindings']),
              'status': 'SIMULATION_READY_FOR_REVIEW' if mode == 'simulate' else 'BROADCAST_RECEIPTS_CONFIRMED_READBACK_PENDING',
              'notEstablished': ['Full runtime/source equivalence and deployment role-history gate',
                                 'Protocol state readback, canary/soak, governance unpause',
                                 'Exclusive control against other processes using the same broadcaster key']}
    if mode == 'broadcast':
        public['receipts'] = confirmed_receipts(rpc, rows)
        if plan['stage'] == 'helpers':
            block = checked_block(rpc, 'finalized')
            if uint(block['number']) < max(row['blockNumber'] for row in public['receipts']):
                raise Stop('Helper readback block precedes the deployment receipts.')
            with encoders(plan):
                checks = base.Checks(rpc, block)
                helpers = []
                for index, row in enumerate(rows):
                    checks.call('helper.owner', row['address'], 'owner()', 'address', OWNER)
                    checks.call('helper.chain', row['address'], 'BSC_TESTNET_CHAIN_ID()', 'uint', 97)
                    helpers.append({'role': base.CONTRACT_AUTHORITIES[index], **checks.code('helper', row['address'])})
                if any(not item['pass'] for item in checks.rows):
                    raise Stop('Finalized helper owner/code/chain readback failed.')
            if (checked_block(rpc, block['number'])['hash'].lower() != block['hash'].lower()
                    or uint(checked_block(rpc, 'finalized')['number']) < uint(block['number'])
                    or uint(rpc.get('eth_chainId', [])) != 97):
                raise Stop('Helper finalized readback block changed.')
            public['helpers'] = helpers
            public['helperReadbackBlock'] = {'number': uint(block['number']), 'hash': block['hash']}
            public['status'] = 'HELPERS_FINALIZED_OWNER_READBACK_COMPLETE'
    export_guard(public, key, url)
    evidence = HERE / 'driver-evidence'
    evidence.mkdir(exist_ok=True)
    output = contained(evidence / (attempt_id + '-' + plan['stage'] + '.json'), evidence)
    write_new(output, public)
    write_new(attempt / 'success.json', {'publicEvidenceSHA256': sha(output), 'planSHA256': plan_sha})
    if mode == 'broadcast':
        # Preserve the completed lock record; never clear it after any failure path.
        active = contained(PRIVATE / 'active-broadcast.json', PRIVATE)
        active.rename(contained(attempt / 'completed-broadcast-guard.json', PRIVATE))
    return output


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('prepare', 'simulate', 'broadcast'), default='prepare')
    parser.add_argument('--stage', choices=TARGETS)
    parser.add_argument('--inputs', type=Path)
    parser.add_argument('--prepared', type=Path)
    parser.add_argument('--simulation', type=Path)
    parser.add_argument('--review-sha256')
    args = parser.parse_args(argv)
    if args.mode == 'prepare':
        if not args.stage or args.prepared or args.simulation or args.review_sha256:
            raise Stop('Preparation requires one stage; execution/review flags are refused.')
        run = prepare(args.stage, args.inputs.resolve() if args.inputs else None)
        print(json.dumps({'status': 'PREPARED_NO_SECRET_READ_OR_NETWORK', 'prepared': str(run)}))
    else:
        if not args.prepared or args.stage or args.inputs:
            raise Stop('Execution requires an existing frozen stage, not new inputs.')
        if args.mode == 'simulate' and (args.simulation or args.review_sha256):
            raise Stop('Simulation does not accept broadcast review flags.')
        output = execute(args.prepared.resolve(), args.mode, args.simulation, args.review_sha256)
        print(json.dumps({'status': 'PUBLIC_EVIDENCE_WRITTEN', 'evidence': str(output)}))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Stop as error:
        # Stop messages are fixed driver literals, never provider or credential content.
        print('Deployment driver stopped: ' + str(error), file=sys.stderr)
        raise SystemExit(2)
    except base.VerificationError:
        print('Deployment driver stopped at a validation gate; private stage evidence may require review.', file=sys.stderr)
        raise SystemExit(2)
    except Exception:
        # Never print arbitrary exception, provider, argv/env or artifact text.
        print('Deployment driver stopped on an unexpected error; no raw diagnostics were published.', file=sys.stderr)
        raise SystemExit(2)
