"""Bounded offline second review of the fixed 45-row protocol simulation. No RPC/tools."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

from eth_abi import encode
from eth_utils import keccak
import rlp

ROOT = Path(__file__).resolve().parents[4]
D = ROOT / 'deployments/bsc-testnet-v24'
SIM = D / 'driver-evidence/20260920T150043342401Z-simulate-protocol.json'
SIM_SHA = '865682b0dfdc01e59fcbf48dbbf5bccddd648b7d24b700293cac30a710fe943c'
CREATES = ['SIN', 'IntentValidator', 'ProtocolConfigRegistry', 'AtomCore', 'EscrowVault',
           'SettlementFeePolicy', 'AssetRegistry', 'DelegationManager', 'ArbitrationAwardAuthority',
           'ArbitrationCaseManager', 'SettlementEngine', 'TimeExecutor', 'ATPMetadataRegistry',
           'ATPReceipt', 'SessionExecutorFactory']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def canonical(arg):
    return '(' + ','.join(canonical(a) for a in arg['components']) + ')' + arg['type'][5:] if arg['type'].startswith('tuple') else arg['type']


def main():
    bindings = {}
    checks = []
    def bind(path):
        path = path.resolve()
        value = sha(path)
        key = str(path)
        assert key not in bindings or bindings[key] == value
        bindings[key] = value
        return value
    def check(name, passed):
        checks.append({'check': name, 'matches': bool(passed)})
        if not passed:
            raise AssertionError(name)
    bind(Path(__file__))
    check('exact selected simulation SHA256', bind(SIM) == SIM_SHA)
    sim = read(SIM)
    inputs_path = D / 'public-inputs.json'
    input_sha = bind(inputs_path)
    public = read(inputs_path)
    inp = {k: v.lower() for k, v in public['inputs'].items()}
    sender = inp['EXPECTED_DEPLOYER']
    rows = sim['transactions']
    check('exact 45-row successful chain97 protocol simulation', len(rows) == 45 and sim['status'] == 'SIMULATION_READY_FOR_REVIEW' and sim['stage'] == 'protocol' and sim['chainId'] == 97)
    check('exact contiguous nonces15..59', [r['nonce'] for r in rows] == list(range(15, 60)) and sim['preflight']['nonce'] == 15)
    check('zero value, expected delegate, fixed positive gas price/limits', all(r['from'] == sender and int(r['valueWei']) == 0 and r['gasPriceWei'] == sim['preflight']['gasPriceWei'] and int(r['gasPriceWei']) > 0 and type(r['gasLimit']) is int and r['gasLimit'] > 0 for r in rows))
    budget = sum(r['gasLimit'] * int(r['gasPriceWei']) for r in rows)
    check('exact gas budget and recorded balance coverage', budget == int(sim['maximumGasCostWei']) and budget <= int(sim['preflight']['balanceWei']))
    plan_path = ROOT / '.audit-tools/testnet-deployment-v24' / sim['runId'] / 'plan.json'
    check('simulation binds exact prepared plan', bind(plan_path) == sim['planSHA256'])
    plan = read(plan_path)
    source_digest = hashlib.sha256(json.dumps(plan['repositoryBindings'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    check('source inventory digest and exact public input document', source_digest == sim['sourceBindingsSHA256'] and plan['publicDocument'] == public)
    for relative, expected in plan['repositoryBindings'].items():
        check('prepared source current hash: ' + relative, bind(ROOT / relative) == expected)
    created = [r for r in rows if r['kind'] == 'CREATE']
    calls = [r for r in rows if r['kind'] == 'CALL']
    check('15 exact ordered outer creates and 30 calls', [r['contract'] for r in created] == CREATES and len(calls) == 30)
    modules = {r['contract']: r['address'] for r in created}
    bundle_path = D / 'protocol-runtime-artifact-bundle.json'
    bind(bundle_path)
    bundle = read(bundle_path)
    artifacts = {}
    build_path = D / bundle['modules']['SIN']['buildInfo']
    check('exact retained build-info', bind(build_path) == bundle['modules']['SIN']['buildInfoSHA256'])
    build = read(build_path)
    compiler_sources = build['input']['sources']
    check('nonempty embedded compiler source set', bool(compiler_sources))
    for name, entry in compiler_sources.items():
        source_path = (ROOT / name).resolve()
        check('compiler source belongs to bound plan: ' + name,
              source_path.is_relative_to(ROOT) and name in plan['repositoryBindings'] and set(entry) == {'content'})
        raw = source_path.read_bytes()
        embedded = entry['content'].encode('utf-8')
        check('embedded compiler source bytes: ' + name, raw == embedded or raw.replace(b'\r\n', b'\n') == embedded)
    for name in CREATES:
        record = bundle['modules'][name]
        path = D / record['artifact']
        check('artifact hash: ' + name, bind(path) == record['artifactSHA256'])
        art = read(path)
        artifacts[name] = art
        metadata = json.loads(art['rawMetadata'])
        source, target = next(iter(metadata['settings']['compilationTarget'].items()))
        compiled = build['output']['contracts'][source][name]
        check('compiler ABI/metadata/creation binding: ' + name,
              target == name and art['abi'] == compiled['abi'] and art['rawMetadata'] == compiled['metadata']
              and art['bytecode']['object'].removeprefix('0x') == compiled['evm']['bytecode']['object'].removeprefix('0x'))
    constructor_values = {
        'SIN': [inp['SIN_INITIAL_HOLDER'], int(inp['SIN_INITIAL_SUPPLY'])], 'IntentValidator': [],
        'ProtocolConfigRegistry': [sender, sender], 'AtomCore': [modules['ProtocolConfigRegistry'], modules['IntentValidator']],
        'EscrowVault': [sender, modules['AtomCore']],
        'SettlementFeePolicy': [sender, inp['ATP_PAUSER'], modules['EscrowVault'], modules['SIN'], inp['ATP_COMPANY_TREASURY'], inp['ATP_ECOSYSTEM_TREASURY'], inp['ATP_DISPUTE_FEE_TREASURY']],
        'AssetRegistry': [sender, modules['AtomCore']], 'DelegationManager': [sender, modules['AtomCore']],
        'ArbitrationAwardAuthority': [inp['ATP_AWARD_MEMBER_1'], inp['ATP_AWARD_MEMBER_2'], inp['ATP_AWARD_MEMBER_3']],
        'ArbitrationCaseManager': [modules['AtomCore'], inp['ATP_SINERA_APPROVAL_AUTHORITY'], inp['ATP_SINERA_EXECUTION_AUTHORITY'], inp['ATP_CASE_AUTHORITY'], modules['ArbitrationAwardAuthority']],
        'SettlementEngine': [sender, modules['AtomCore'], modules['EscrowVault'], modules['AssetRegistry'], modules['SettlementFeePolicy']],
        'TimeExecutor': [modules['AtomCore']], 'ATPMetadataRegistry': [modules['AtomCore']],
        'ATPReceipt': [modules['AtomCore'], modules['ATPMetadataRegistry']],
        'SessionExecutorFactory': [modules['AtomCore'], modules['DelegationManager']],
    }
    for row in created:
        name = row['contract']
        art = artifacts[name]
        ctor = next((a for a in art['abi'] if a['type'] == 'constructor'), {'inputs': []})
        data = bytes.fromhex(art['bytecode']['object'].removeprefix('0x')) + encode([canonical(a) for a in ctor['inputs']], constructor_values[name])
        predicted = '0x' + keccak(rlp.encode([bytes.fromhex(sender[2:]), row['nonce']]))[-20:].hex()
        check('complete initcode/constructor and RLP CREATE address: ' + name, '0x' + data.hex() == row['input'] and row['address'] == predicted and row['to'] is None)
    def literal(path, identifier):
        text = path.read_text()
        return re.search(r'\b' + identifier + r'\s*=\s*keccak256\(\s*"([^"]+)"', text)[1]
    committee = keccak(encode(['bytes32', 'address', 'address', 'address', 'uint256'], [keccak(text=literal(ROOT/'src/resolution/ArbitrationAwardAuthority.sol', 'COMMITTEE_TYPEHASH')), *constructor_values['ArbitrationAwardAuthority'], 2]))
    profile = keccak(encode(['bytes32', 'address', 'address', 'address', 'address', 'bytes32'], [keccak(text=literal(ROOT/'src/libraries/ATPHashing.sol', 'AUTHORITY_PROFILE_TYPEHASH')), inp['ATP_SINERA_APPROVAL_AUTHORITY'], inp['ATP_SINERA_EXECUTION_AUTHORITY'], inp['ATP_CASE_AUTHORITY'], modules['ArbitrationAwardAuthority'], committee]))
    config_values = [modules[name] for name in ['EscrowVault', 'AssetRegistry', 'SettlementFeePolicy', 'SettlementEngine', 'DelegationManager', 'ArbitrationCaseManager']] + [profile]
    config_id = keccak(encode(['bytes32', 'uint256', *(['address']*7), 'bytes32'], [keccak(text=literal(ROOT/'src/libraries/ATPConstants.sol', 'CONFIG_ID_DOMAIN')), 97, modules['AtomCore'], *config_values]))
    expected_calls = []
    def add(target, signature, values):
        expected_calls.append((target, signature, values))
    def role(target, name, receiver, grant=True):
        add(target, 'grantRole(bytes32,address)' if grant else 'renounceRole(bytes32,address)', [bytes(32) if name == 'DEFAULT_ADMIN_ROLE' else keccak(text=name), receiver])
    add('ProtocolConfigRegistry', 'bindAtomCore(address)', [modules['AtomCore']])
    add('AtomCore', 'pauseCreation()', [])
    for stable in ('ATP_USDT', 'ATP_USDC'): add('SettlementFeePolicy', 'enableStablecoin(address)', [inp[stable]])
    for target, name in [('EscrowVault','DEPOSITOR_ROLE'), ('AssetRegistry','RESERVER_ROLE'), ('DelegationManager','CONSUMER_ROLE')]: role(target,name,modules['AtomCore'])
    role('AssetRegistry','ISSUER_ROLE',inp['ATP_ISSUER'])
    role('EscrowVault','EMERGENCY_ROLE',inp['ATP_EMERGENCY'])
    add('ProtocolConfigRegistry','registerConfig((address,address,address,address,address,address,bytes32))',[tuple(config_values)])
    add('ProtocolConfigRegistry','activateConfig(bytes32)',[config_id])
    for target,name,receiver in [('ProtocolConfigRegistry','GOVERNANCE_ROLE','ATP_GOVERNANCE'),('ProtocolConfigRegistry','PAUSER_ROLE','ATP_PAUSER'),('SettlementFeePolicy','POLICY_ADMIN_ROLE','ATP_GOVERNANCE')]: role(target,name,inp[receiver])
    controlled = ['ProtocolConfigRegistry','SettlementFeePolicy','EscrowVault','AssetRegistry','DelegationManager','SettlementEngine']
    for target in controlled: role(target,'DEFAULT_ADMIN_ROLE',inp['ATP_ADMIN'])
    for target,name in [('ProtocolConfigRegistry','PAUSER_ROLE'),('ProtocolConfigRegistry','GOVERNANCE_ROLE'),('SettlementFeePolicy','POLICY_ADMIN_ROLE'),('AssetRegistry','ISSUER_ROLE')]: role(target,name,sender,False)
    for target in controlled: role(target,'DEFAULT_ADMIN_ROLE',sender,False)
    check('exact expected call positions', [r['nonce'] for r in calls] == [19,20,*range(32,60)] and len(expected_calls) == 30)
    for row, (target, signature, values) in zip(calls, expected_calls):
        functions = {a['name']+'('+','.join(canonical(x) for x in a['inputs'])+')': a for a in artifacts[target]['abi'] if a['type'] == 'function'}
        check('method in target ABI: nonce' + str(row['nonce']), signature in functions)
        fn = functions[signature]
        data = keccak(text=signature)[:4] + encode([canonical(a) for a in fn['inputs']], values)
        check('exact target and full calldata: nonce' + str(row['nonce']), row['to'] == row['address'] == modules[target] and row['contract'] == target and row['input'] == '0x'+data.hex())
    independent = {'committeeHash':'0x'+committee.hex(), 'authorityProfileHash':'0x'+profile.hex(), 'configId':'0x'+config_id.hex()}
    root_check = D/'protocol-simulation-call-check-20260920.json'
    bind(root_check)
    root_report = read(root_check)
    check('agrees with separately retained call check', root_report['simulationSHA256']==SIM_SHA and root_report['publicInputsSHA256']==input_sha and root_report['derivedCommitteeHash']==independent['committeeHash'] and root_report['derivedAuthorityProfileHash']==independent['authorityProfileHash'] and root_report['derivedConfigId']==independent['configId'])
    after = {p:sha(Path(p)) for p in bindings}
    check('all bound public/source/artifact/plan inputs unchanged', bindings == after)
    out = Path(__file__).resolve().parent/'runs'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    result = {'status':'EXACT_45_SIMULATED_TRANSACTIONS_MATCH','simulationSHA256':SIM_SHA,'publicInputsSHA256':input_sha,'checks':checks,'derived':independent,'transactionCount':45,'outerCreates':15,'calls':30,'nonceFirst':15,'nonceLast':59,'maximumGasCostWei':str(budget),'recordedBalanceWei':sim['preflight']['balanceWei'],'bindingsBefore':bindings,'bindingsAfter':after,'scope':'Independent offline comparison only; no RPC, signing, compiler, transaction sending, receipt/finality/runtime/storage claim. Keccak/ABI/RLP use the existing local Python packages.','python':{'path':sys.executable,'sha256':sha(Path(sys.executable))}}
    output = out/'result.json'
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'checks':len(checks),'result':str(output),'sha256':sha(output),'budgetWei':str(budget)},indent=2))


if __name__ == '__main__': main()
