"""Read-only offline consistency of retained protocol deployment evidence.

Only local, hash-bound cast Keccak is invoked; no project validators, RPC, keys,
compiler, signing or broadcast are used. This does not independently fetch receipts.
"""
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[4]
PUBLIC = ROOT / 'deployments/bsc-testnet-v24'
SIM = PUBLIC / 'driver-evidence/20260920T150043342401Z-simulate-protocol.json'
ACTUAL = PUBLIC / 'driver-evidence/20260920T151041333658Z-broadcast-protocol.json'
REVIEWED_SIM_SHA = '865682b0dfdc01e59fcbf48dbbf5bccddd648b7d24b700293cac30a710fe943c'
ORDER = ('SIN', 'IntentValidator', 'ProtocolConfigRegistry', 'AtomCore', 'EscrowVault',
         'SettlementFeePolicy', 'AssetRegistry', 'DelegationManager', 'ArbitrationAwardAuthority',
         'ArbitrationCaseManager', 'SettlementEngine', 'TimeExecutor', 'ATPMetadataRegistry',
         'ATPReceipt', 'SessionExecutorFactory')
SENDER = '0x181900c2a330207f8f2b1659d08bb589a474a17f'


def require(value, label):
    if not value:
        raise ValueError(label)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def word(value):
    return value.to_bytes(32, 'big') if type(value) is int else bytes.fromhex(value[2:].zfill(64))


def main():
    manifest_path = PUBLIC / 'deployment-manifest.json'
    inputs_path = PUBLIC / 'public-inputs.json'
    creation_path = PUBLIC / 'protocol-creation-check-20260920.json'
    call_path = PUBLIC / 'protocol-simulation-call-check-20260920.json'
    bundle_path = PUBLIC / 'protocol-runtime-artifact-bundle.json'
    files = [SIM, ACTUAL, manifest_path, inputs_path, creation_path, call_path, bundle_path,
             ROOT / 'script/DeployATP.s.sol', ROOT / 'src/delegation/SessionExecutorFactory.sol',
             ROOT / 'src/libraries/ATPConstants.sol', ROOT / 'src/libraries/ATPHashing.sol',
             ROOT / 'src/config/ProtocolConfigRegistry.sol', Path(__file__)]
    before = {str(path.relative_to(ROOT)): sha(path) for path in files}
    require(sha(SIM) == REVIEWED_SIM_SHA, 'Reviewed simulation hash differs')
    located = shutil.which('cast')
    require(located is not None, 'Local Keccak unavailable')
    encoder = Path(located).resolve()
    encoder_sha = sha(encoder)
    env = {key: value for key, value in os.environ.items() if key.upper() in
           {'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'TEMP', 'TMP', 'PROCESSOR_ARCHITECTURE'}}
    hashes = {}

    def keccak(raw):
        require(type(raw) is bytes, 'Keccak accepts public bytes only')
        require(sha(encoder) == encoder_sha, 'Keccak executable changed')
        if raw not in hashes:
            value = subprocess.run([str(encoder), 'keccak', '0x' + raw.hex()], env=env,
                                   cwd=ROOT, capture_output=True, text=True, timeout=20, check=True).stdout.strip().lower()
            require(re.fullmatch(r'0x[0-9a-f]{64}', value) is not None, 'Invalid local digest')
            hashes[raw] = value
        require(sha(encoder) == encoder_sha, 'Keccak executable changed')
        return hashes[raw]

    def create(sender, nonce):
        # All observed nonces and internal nonce 1 fit the single-byte RLP form.
        require(type(nonce) is int and 0 < nonce < 128, 'Outside reviewed short-nonce formula')
        encoded = bytes.fromhex('d694' + sender[2:]) + bytes([nonce])
        return '0x' + keccak(encoded)[-40:]

    simulation, actual, manifest, inputs, creation, calls = map(read,
        [SIM, ACTUAL, manifest_path, inputs_path, creation_path, call_path])
    for key in ('schemaVersion', 'protocolVersion', 'chainId', 'stage', 'runId', 'planSHA256',
                'broadcaster', 'owner', 'sourceBindingsSHA256'):
        require(actual[key] == simulation[key], 'Simulation/broadcast identity differs: ' + key)
    require(actual['chainId'] == manifest['chainId'] == 97 and actual['stage'] == 'protocol', 'Wrong chain/stage')
    require(actual['status'] == 'BROADCAST_RECEIPTS_CONFIRMED_READBACK_PENDING', 'Unexpected actual status')
    require(simulation['status'] == 'SIMULATION_READY_FOR_REVIEW', 'Unexpected simulation status')
    require(actual['broadcaster'] == SENDER, 'Unexpected broadcaster')
    body = lambda rows: [{key: value for key, value in row.items() if key != 'hash'} for row in rows]
    require(body(actual['transactions']) == body(simulation['transactions']), 'Transaction bodies differ')
    rows, receipts = actual['transactions'], actual['receipts']
    require(len(rows) == len(receipts) == 45, 'Expected 45 transactions/receipts')
    require([row['nonce'] for row in rows] == list(range(15, 60)), 'Nonce range/gap differs')
    require(actual['preflight']['nonce'] == simulation['preflight']['nonce'] == 15, 'Preflight nonce differs')
    require(len({row['hash'] for row in rows}) == 45, 'Duplicate transaction hash')
    modules = manifest['modules']
    create_rows = [row for row in rows if row['kind'] == 'CREATE']
    require([row['contract'] for row in create_rows] == list(ORDER), 'Outer creation order differs')
    require(len([row for row in rows if row['kind'] == 'CALL']) == 30, 'Expected 30 calls')
    require(set(modules) == set(ORDER) | {'SessionExecutor'}, 'Expected exactly 16 manifest modules')
    require(len(set(modules.values())) == 16, 'Duplicate module address')
    summary, observed_block_hashes = [], {}
    for row, receipt in zip(rows, receipts):
        require(row['from'] == SENDER and row['valueWei'] == '0', 'Unexpected sender/value')
        require(re.fullmatch(r'0x[0-9a-f]{64}', row['hash']) is not None, 'Invalid transaction hash')
        require(receipt['transactionHash'] == row['hash'] and type(receipt['status']) is int
                and receipt['status'] == 1, 'Receipt identity/status differs')
        require(row['gasPriceWei'] == receipt['effectiveGasPriceWei'] == '100000000', 'Legacy gas price differs')
        require(type(receipt['gasUsed']) is int and 0 < receipt['gasUsed'] <= row['gasLimit'], 'Gas use outside bound')
        block, block_hash = receipt['blockNumber'], receipt['blockHash']
        require(type(block) is int and re.fullmatch(r'0x[0-9a-f]{64}', block_hash) is not None, 'Invalid block identity')
        require(block not in observed_block_hashes or observed_block_hashes[block] == block_hash, 'Inconsistent same-block hash')
        observed_block_hashes[block] = block_hash
        if row['kind'] == 'CREATE':
            require(row['to'] is None and receipt['contractAddress'] == row['address']
                    == modules[row['contract']] == create(SENDER, row['nonce']), 'CREATE address mismatch')
        else:
            require(row['kind'] == 'CALL' and row['to'] == row['address']
                    and row['address'] in modules.values() and receipt['contractAddress'] is None, 'CALL target/receipt mismatch')
        summary.append({'nonce': row['nonce'], 'kind': row['kind'], 'contract': row['contract'],
                        'transactionHash': row['hash'], 'address': row['address'], 'blockNumber': block,
                        'gasUsed': receipt['gasUsed'], 'gasCostWei': str(receipt['gasUsed'] * 100000000)})
    blocks = [receipt['blockNumber'] for receipt in receipts]
    require(blocks == sorted(blocks), 'Receipt blocks do not follow nonce order')
    require(manifest['deploymentFromBlock'] == min(blocks)
            and manifest['deploymentToBlock'] == max(blocks), 'Manifest receipt range differs')
    predicted_internal = create(modules['SessionExecutorFactory'], 1)
    require(modules['SessionExecutor'] == predicted_internal, 'Internal factory nonce-1 prediction differs')

    values = inputs['inputs']
    committee_type = b'ArbitrationAwardCommittee(address firstMember,address secondMember,address thirdMember,uint256 threshold)'
    committee = keccak(b''.join(word(value) for value in [keccak(committee_type),
        values['ATP_AWARD_MEMBER_1'], values['ATP_AWARD_MEMBER_2'], values['ATP_AWARD_MEMBER_3'], 2]))
    profile_type = b'AuthorityProfile(address sineraApprovalAuthority,address sineraExecutionAuthority,address caseAuthority,address awardAuthority,bytes32 awardCommitteeHash)'
    profile = keccak(b''.join(word(value) for value in [keccak(profile_type),
        values['ATP_SINERA_APPROVAL_AUTHORITY'], values['ATP_SINERA_EXECUTION_AUTHORITY'],
        values['ATP_CASE_AUTHORITY'], modules['ArbitrationAwardAuthority'], committee]))
    config_modules = [modules[name] for name in ('EscrowVault', 'AssetRegistry', 'SettlementFeePolicy',
                      'SettlementEngine', 'DelegationManager', 'ArbitrationCaseManager')]
    config = keccak(b''.join(word(value) for value in [keccak(b'ATP_CONFIG_ID_V2_4'), 97,
                                                    modules['AtomCore'], *config_modules, profile]))
    require(config == manifest['configId'] == calls['derivedConfigId'], 'Config ID derivation differs')
    require(committee == calls['derivedCommitteeHash'] and profile == calls['derivedAuthorityProfileHash'], 'Committee/profile differs')
    require(calls['simulationSHA256'] == sha(SIM) and calls['publicInputsSHA256'] == sha(inputs_path), 'Prior CALL report binding differs')
    register = keccak(b'registerConfig((address,address,address,address,address,address,bytes32))')[:10]
    register += b''.join(word(value) for value in [*config_modules, profile]).hex()
    activate = keccak(b'activateConfig(bytes32)')[:10] + config[2:]
    for nonce, data in ((39, register), (40, activate)):
        row = rows[nonce - 15]
        require(row['kind'] == 'CALL' and row['to'] == modules['ProtocolConfigRegistry'] and row['input'] == data,
                'Configuration calldata differs')

    require(creation['status'] == 'OFFLINE_COMPLETE_CREATE_INPUTS_PASS'
            and creation['driverStatus'] == actual['status'] and creation['transactionCount'] == 45
            and creation['modules'] == modules, 'Creation check identity differs')
    require(creation['inputToolBindingsBefore'] == creation['inputToolBindingsAfter'], 'Creation evidence binding changed')
    for path in (ACTUAL, manifest_path, inputs_path, bundle_path):
        require(creation['inputToolBindingsBefore'][str(path.resolve())] == sha(path), 'Creation check public input hash differs')
    require(len(creation['outerCreates']) == 15, 'Creation check count differs')
    for tx, checked in zip(create_rows, creation['outerCreates']):
        raw = bytes.fromhex(tx['input'][2:])
        require(checked['pass'] is True and checked['contract'] == tx['contract']
                and checked['address'] == tx['address'] and checked['nonce'] == tx['nonce']
                and checked['completeInputBytes'] == len(raw)
                and checked['completeInputSHA256'] == hashlib.sha256(raw).hexdigest(), 'Creation input receipt linkage differs')
    require(creation['internalCreation']['predictedAddress'] == predicted_internal
            and creation['internalCreation']['claim'] == 'ADDRESS_FORMULA_ONLY_NO_INTERNAL_TRACE', 'Internal claim differs')
    gas = sum(item['gasUsed'] for item in receipts)
    cost = sum(item['gasUsed'] * int(item['effectiveGasPriceWei']) for item in receipts)
    maximum = sum(item['gasLimit'] * int(item['gasPriceWei']) for item in rows)
    require(str(maximum) == actual['maximumGasCostWei'] == simulation['maximumGasCostWei'], 'Maximum gas budget differs')
    require(cost <= maximum <= int(actual['preflight']['balanceWei']), 'Gas cost exceeds reviewed budget/balance')
    after = {str(path.relative_to(ROOT)): sha(path) for path in files}
    require(before == after and sha(encoder) == encoder_sha, 'Review inputs or hash tool changed')
    result = {'schemaVersion': 1, 'status': 'OFFLINE_PUBLISHED_RECEIPT_CONSISTENCY_PASS',
              'timeUTC': datetime.now(timezone.utc).isoformat(), 'reviewedSimulationSHA256': REVIEWED_SIM_SHA,
              'bindingsBefore': before, 'bindingsAfter': after,
              'keccakTool': {'path': str(encoder), 'sha256BeforeAndAfter': encoder_sha, 'uniquePublicCalls': len(hashes)},
              'transactions': 45, 'successfulPublishedReceipts': 45, 'exactBodiesMatch': True,
              'nonceFrom': 15, 'nonceTo': 59, 'outerCreates': 15, 'calls': 30,
              'deploymentFromBlock': min(blocks), 'deploymentToBlock': max(blocks),
              'configId': config, 'committeeHash': committee, 'authorityProfileHash': profile,
              'internalAddressFormula': {'factory': modules['SessionExecutorFactory'], 'nonce': 1,
                                         'predicted': predicted_internal, 'traceVerified': False},
              'gasUsed': gas, 'actualPublishedCostWei': str(cost), 'actualPublishedCostTBNB': str(Decimal(cost) / 10**18),
              'maximumGasCostWei': str(maximum), 'receipts': summary,
              'notEstablished': ['Independent RPC receipt provenance, canonicality or finality',
                                 'Runtime/source equivalence, current protocol state or role history',
                                 'Internal CREATE trace/execution, canary/soak or unpause readiness']}
    run = Path(__file__).parent / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run.mkdir(parents=True)
    output = run / 'result.json'
    with output.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, indent=2)
        handle.write('\n')
    print(json.dumps({'status': result['status'], 'result': str(output.relative_to(ROOT)),
                      'sha256': sha(output), 'gasUsed': gas, 'costTBNB': result['actualPublishedCostTBNB']}))


if __name__ == '__main__':
    main()
