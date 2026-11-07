"""Explicit testnet owner challenge signing and read-only authority checks.

Signs an EIP-191 diagnostic message, never an ATP settlement or a transaction.
Requires deployed public inputs/manifest. No send RPC methods are available.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import secrets
import sys

from eth_abi import encode, decode
from eth_account import Account
from eth_account.messages import encode_defunct
from eth_utils import keccak

import verify_deployment as base

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OWNER = '0x282be18838d7079c215f49749a9606d77e00888b'
MAGIC = bytes.fromhex('1626ba7e')
INVALID = bytes.fromhex('ffffffff')


class ReadRpc(base.Rpc):
    def __init__(self, endpoint):
        self._url, self.calls = endpoint, 0


def calldata(signature, types=(), values=()):
    return '0x' + (keccak(text=signature)[:4] + encode(list(types), list(values))).hex()


def checked_block(block):
    if not isinstance(block, dict) or not base.hash32(block.get('hash')):
        raise ValueError('Invalid block identity')
    if any(not isinstance(block.get(field), str) or not re.fullmatch(r'0x[0-9a-fA-F]+', block[field])
           for field in ('number', 'timestamp')):
        raise ValueError('Invalid block quantity')
    return {field: block[field] for field in ('number', 'hash', 'timestamp')}


def load_credentials():
    selected = {}
    path = ROOT / '.audit-tools/testnet-secrets/legacy-test-wallets.env'
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        name, separator, value = line.partition('=')
        name = name.strip()
        if separator and name in ('SMOKE_SELLER_PRIVATE_KEY', 'BSC_TESTNET_RPC_URL'):
            if name in selected:
                raise ValueError('Duplicate credential')
            selected[name] = value.strip().strip('\"\'')
    return selected['SMOKE_SELLER_PRIVATE_KEY'], selected['BSC_TESTNET_RPC_URL']


def run(inputs_path, manifest_path, output):
    if output.exists() or output.resolve().parent != HERE:
        raise ValueError('Use a new top-level public output file')
    bound_files = (inputs_path, manifest_path, Path(__file__), Path(base.__file__), ROOT / 'script/DeployATP.s.sol')
    bindings = {str(p): base.sha256(p) for p in bound_files}
    document = base.load_json(inputs_path)
    inputs = base.validate_inputs(document)
    manifest = base.validate_manifest(base.load_json(manifest_path))
    wallets = [inputs[key] for key in base.CONTRACT_AUTHORITIES]
    if len(set(wallets)) != 3 or wallets != [inputs[key] for key in base.MEMBERS]:
        raise ValueError('Unexpected test committee')
    if any(inputs[key] != OWNER for key in ('ATP_ADMIN', 'ATP_GOVERNANCE', 'ATP_PAUSER')):
        raise ValueError('Unexpected owner plan')
    # Public inputs are checked before opening the authorized credential copy.
    key, endpoint = load_credentials()
    account = Account.from_key(key)
    if account.address.lower() != OWNER:
        raise ValueError('Unexpected owner key')
    rpc = ReadRpc(endpoint)
    if rpc.get('eth_chainId', []) != '0x61':
        raise ValueError('Unexpected chain')
    block = checked_block(rpc.get('eth_getBlockByNumber', ['finalized', False]))
    canonical = checked_block(rpc.get('eth_getBlockByNumber', [block['number'], False]))
    if canonical != block or int(block['number'], 16) < manifest['deploymentToBlock']:
        raise ValueError('Deployment not present in finalized canonical snapshot')
    core = manifest['modules']['AtomCore']
    challenge = {
        'purpose': 'ATP_TESTNET_AUTHORITY_CONTROL_DIAGNOSTIC_ONLY_V1',
        'warning': 'Not a transaction, intent, settlement, dispute decision or arbitration award.',
        'chainId': 97, 'core': core, 'authorityWallets': wallets, 'owner': OWNER,
        'blockHash': block['hash'], 'nonce': secrets.token_hex(16),
        'createdAtUtc': datetime.now(timezone.utc).isoformat(),
    }
    message = json.dumps(challenge, sort_keys=True, separators=(',', ':'))
    signed = Account.sign_message(encode_defunct(text=message), key)
    if Account.recover_message(encode_defunct(text=message), signature=signed.signature).lower() != OWNER:
        raise ValueError('Signature recovery mismatch')
    checks = []

    def call(target, data, result_type, sender=None):
        tx = {'to': target, 'data': data}
        if sender:
            tx['from'] = sender
        raw = rpc.get('eth_call', [tx, block['number']])
        return decode([result_type], bytes.fromhex(raw[2:]))[0]

    def require(name, actual, expected):
        if actual != expected:
            raise ValueError('Control check failed')
        checks.append({'check': name, 'pass': True})

    require('core remains creation-paused', call(core, calldata('paused()'), 'bool'), True)
    version_call = calldata('protocolVersion()')
    for name, wallet in zip(base.CONTRACT_AUTHORITIES, wallets):
        code = rpc.get('eth_getCode', [wallet, block['number']])
        require(name + '.runtime', '0x' + keccak(bytes.fromhex(code[2:])).hex(),
                document['externalContracts'][name]['runtimeKeccak256'].lower())
        require(name + '.owner', call(wallet, calldata('owner()'), 'address'), OWNER)
        valid = calldata('isValidSignature(bytes32,bytes)', ('bytes32', 'bytes'),
                         (signed.message_hash, signed.signature))
        require(name + '.signedChallenge', call(wallet, valid, 'bytes4'), MAGIC)
        malformed = calldata('isValidSignature(bytes32,bytes)', ('bytes32', 'bytes'),
                             (signed.message_hash, b''))
        require(name + '.emptySignatureRejected', call(wallet, malformed, 'bytes4'), INVALID)
        execute = calldata('execute(address,uint256,bytes)', ('address', 'uint256', 'bytes'),
                           (core, 0, bytes.fromhex(version_call[2:])))
        forwarded = call(wallet, execute, 'bytes', OWNER)
        require(name + '.ownerExecutionReadOnly', decode(['string'], forwarded)[0], '2.4.0')

    award = manifest['modules']['ArbitrationAwardAuthority']
    pair = encode(['(address,bytes)', '(address,bytes)'],
                  [(wallets[0], signed.signature), (wallets[1], signed.signature)])
    duplicate = encode(['(address,bytes)', '(address,bytes)'],
                       [(wallets[0], signed.signature), (wallets[0], signed.signature)])
    for name, proof, expected in (
        ('two distinct controlled committee wallets', pair, MAGIC),
        ('duplicate committee seat rejected', duplicate, INVALID),
        ('trailing zero byte rejected', pair + b'\0', INVALID),
    ):
        data = calldata('isValidSignature(bytes32,bytes)', ('bytes32', 'bytes'),
                        (signed.message_hash, proof))
        require(name, call(award, data, 'bytes4'), expected)
    require('canonical finalized block unchanged',
            checked_block(rpc.get('eth_getBlockByNumber', [block['number'], False])), block)
    require('chain still97', rpc.get('eth_chainId', []), '0x61')
    if any(base.sha256(Path(path)) != digest for path, digest in bindings.items()):
        raise ValueError('Public input/tool binding changed')
    report = {
        'status': 'OWNER_CONTROL_AND_READ_ONLY_AUTHORITY_CHECKS_PASS', 'chainId': 97,
        'block': {k: block[k] for k in ('number', 'hash', 'timestamp')},
        'challengeMessage': message, 'messageDigest': '0x' + bytes(signed.message_hash).hex(),
        'signature': '0x' + bytes(signed.signature).hex(), 'checks': checks,
        'inputsSHA256': base.sha256(inputs_path), 'manifestSHA256': base.sha256(manifest_path),
        'toolSHA256': base.sha256(Path(__file__)), 'rpcCalls': rpc.calls,
        'sourceBindings': bindings,
        'transactionsSent': 0, 'effectiveControllers': 1,
        'scope': 'One EIP-191 diagnostic signature, read-only eth_call; not an ATP award, live settlement, independent quorum or future key-availability proof.',
    }
    serialized = json.dumps(report, indent=2) + '\n'
    if key.lower().removeprefix('0x') in serialized.lower() or endpoint in serialized:
        raise ValueError('Refused credential export')
    with output.open('x', encoding='utf-8') as stream:
        stream.write(serialized)
    print(json.dumps({'status': report['status'], 'checksPassed': len(checks), 'report': str(output)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        run(args.inputs.resolve(), args.manifest.resolve(), args.output.resolve())
    except Exception:
        # Credential/RPC/library exceptions may include sensitive arguments.
        print('Authority control check failed; no transaction was submitted.', file=sys.stderr)
        sys.exit(1)
