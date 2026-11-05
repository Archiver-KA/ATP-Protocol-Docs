"""Read-only, pinned deployment-state and complete-runtime verification for active ATP.

The caller supplies Context; this module never loads credentials or signs/sends.
Legacy state checks are reused with exactly one expected-value change: paused=False.
Compiler metadata dependencies are bound to unchanged src/lib sources. The deployment
script is intentionally outside module dependency closures and has its own evidence.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import importlib.util
import hashlib
import json
from pathlib import Path
import re
import sys

from eth_abi import encode
from eth_utils import keccak

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEGACY = ROOT / 'deployments/bsc-testnet-v24'
DEFAULT_OUT = ROOT / '.audit-tools/testnet-deployment-20261008/project/out'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


linkage = load_module('atp_active_runtime_linkage', LEGACY / 'verify_runtime_linkage.py')
v = linkage.v
_previous_base = sys.modules.get('verify_deployment')
sys.modules['verify_deployment'] = v
try:
    history = load_module('atp_active_role_history', LEGACY / 'verify_role_history.py')
finally:
    if _previous_base is None:
        del sys.modules['verify_deployment']
    else:
        sys.modules['verify_deployment'] = _previous_base


def local_encoder(command, *arguments):
    """Only the pure encodings used by the legacy checks; no shell invocation."""
    if command == 'keccak' and len(arguments) == 1:
        value = arguments[0]
        raw = bytes.fromhex(value[2:]) if value.startswith('0x') else value.encode()
        return '0x' + keccak(raw).hex()
    if command == 'calldata':
        signature, *values = arguments
        match = re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*\(([^()]*)\)', signature)
        if not match:
            raise v.VerificationError('Unsupported pure verification signature.')
        types = match[1].split(',') if match[1] else []
        if len(types) != len(values):
            raise v.VerificationError('Verification argument-count mismatch.')
        converted = []
        for type_, value in zip(types, values):
            if type_.startswith('uint'):
                converted.append(int(value, 0) if value.startswith('0x') else int(value))
            elif type_ == 'bytes32':
                converted.append(bytes.fromhex(value.removeprefix('0x')))
            elif type_ == 'address':
                converted.append(value)
            else:
                raise v.VerificationError('Unsupported pure verification argument type.')
        return '0x' + (keccak(text=signature)[:4] + encode(types, converted)).hex()
    raise v.VerificationError('Disallowed local verification encoder command.')


class ReadOnlyRpc:
    ALLOWED = {'eth_chainId', 'eth_call', 'eth_getCode', 'eth_getBlockByNumber',
               'eth_getBalance', 'eth_getTransactionCount', 'eth_getLogs',
               'eth_getTransactionByHash', 'eth_getTransactionReceipt'}

    def __init__(self, ctx):
        self.ctx, self.calls = ctx, 0

    def get(self, method, params):
        if method not in self.ALLOWED:
            raise v.VerificationError('Non-read RPC forbidden in verification.')
        self.calls += 1
        return self.ctx.rpc(method, params)

    def batch_calls(self, calls):
        if not 1 <= len(calls) <= 100:
            raise v.VerificationError('Read batch size outside 1..100.')
        with ThreadPoolExecutor(max_workers=8) as pool:
            return list(pool.map(lambda item: self.get('eth_call', [item[0], item[1]]), calls))


class ActiveChecks(v.BatchedChecks):
    def call(self, name, target, signature, kind, expected, *args):
        if name == 'AtomCore.creationPaused':
            if expected is not True or signature != 'paused()' or kind != 'bool':
                raise v.VerificationError('Legacy pause check unexpectedly changed.')
            expected = False
        return super().call(name, target, signature, kind, expected, *args)


def declarations_from_ast(ast, fallback_source, declarations):
    if not isinstance(ast, dict) or ast.get('nodeType') != 'SourceUnit':
        return
    source = ast.get('absolutePath', fallback_source)
    for contract in ast.get('nodes', []):
        if contract.get('nodeType') != 'ContractDefinition':
            continue
        for node in contract.get('nodes', []):
            if node.get('nodeType') != 'VariableDeclaration' or node.get('mutability') != 'immutable':
                continue
            if node.get('stateVariable') is not True:
                raise v.VerificationError('Non-state immutable declaration.')
            entry = {'qualifiedName': linkage.canonical_source(source) + ':' + contract['name'] + '.' + node['name'],
                     'type': node['typeDescriptions']['typeString']}
            identifier = str(node['id'])
            if identifier in declarations and declarations[identifier] != entry:
                raise v.VerificationError('Conflicting compiler immutable AST identifiers.')
            declarations[identifier] = entry


def collect_declarations(out):
    declarations = {}
    for path in sorted(out.glob('*/*.json')):
        artifact = v.load_json(path)
        if 'ast' in artifact:
            declarations_from_ast(artifact['ast'], '', declarations)
        if isinstance(artifact.get('output'), dict):
            for source, source_info in artifact['output'].get('sources', {}).items():
                declarations_from_ast(source_info.get('ast'), source, declarations)
    if not declarations:
        raise v.VerificationError('Compiler artifacts need AST: build with ast=true or --ast.')
    return declarations


def runtime_rows(out, inputs, manifest):
    declarations = collect_declarations(out)
    builds = [(path, v.load_json(path)) for path in sorted((out / 'build-info').glob('*.json'))]
    builds = [(path, build) for path, build in builds
              if isinstance(build.get('input'), dict) and isinstance(build.get('output'), dict)]
    linkage.need(builds, 'Complete standard-json compiler input/output is required for source binding.')
    rows, sources = [], {}
    for module in v.MODULES:
        source = linkage.MODULE_SOURCES[module]
        path = out / Path(source).name / (module + '.json')
        artifact = v.load_json(path)
        metadata = json.loads(artifact['rawMetadata'])
        settings = metadata['settings']
        linkage.need(metadata['compiler']['version'] == '0.8.24+commit.e11b9ed9', 'Unexpected solc version.')
        linkage.need(settings.get('compilationTarget') == {source: module}, 'Unexpected module compiler target.')
        linkage.need(settings.get('optimizer') == {'enabled': True, 'runs': 500}
                     and settings.get('viaIR') is True and settings.get('evmVersion') == 'cancun',
                     'Unexpected module compiler settings.')
        linkage.need(settings.get('metadata', {}).get('bytecodeHash') == 'ipfs', 'Unexpected bytecode metadata policy.')
        linkage.need(not artifact['deployedBytecode'].get('linkReferences'), 'Unreviewed external bytecode links.')
        matching = []
        for build_path, build in builds:
            compiled = build['output'].get('contracts', {}).get(source, {}).get(module)
            if compiled and json.loads(compiled.get('metadata', '{}')) == metadata:
                matching.append((build_path, build, compiled))
        linkage.need(len(matching) == 1, 'Missing or ambiguous exact compiler output for ' + module)
        build_path, build, compiled = matching[0]
        linkage.need(build.get('solcVersion') == '0.8.24', 'Unexpected standard-json compiler version.')
        linkage.need(compiled['abi'] == artifact['abi'], 'Artifact ABI differs from compiler output.')
        for kind in ('bytecode', 'deployedBytecode'):
            linkage.need(linkage.bytecode(compiled['evm'][kind]['object']) == linkage.bytecode(artifact[kind]['object']),
                         'Artifact bytecode differs from compiler output.')
        linkage.need(compiled['evm']['deployedBytecode'].get('immutableReferences', {})
                     == artifact['deployedBytecode'].get('immutableReferences', {}),
                     'Artifact immutable references differ from compiler output.')
        for name, entry in metadata['sources'].items():
            canonical = linkage.canonical_source(name)
            relative = Path(canonical)
            current = (ROOT / relative).resolve()
            frozen = (out.parent / name).resolve()
            linkage.need(not relative.is_absolute() and current.is_relative_to(ROOT.resolve())
                         and canonical.startswith(('src/', 'lib/')),
                         'Module source escaped reviewed src/lib inputs.')
            raw, snapshot = current.read_bytes(), frozen.read_bytes()
            linkage.need(raw == snapshot, 'Snapshot differs from current module dependency: ' + name)
            input_source = build['input'].get('sources', {}).get(name, {})
            linkage.need(set(input_source) == {'content'} and isinstance(input_source['content'], str),
                         'Compiler source must contain exact literal content: ' + name)
            compiler_input = input_source['content'].encode('utf-8')
            linkage.need(snapshot == compiler_input or snapshot.replace(b'\r\n', b'\n') == compiler_input,
                         'Compiler literal source differs beyond CRLF normalization: ' + name)
            digest = '0x' + keccak(compiler_input).hex()
            linkage.need(digest == entry['keccak256'].lower(), 'Compiler metadata source hash differs: ' + name)
            binding = {'sourceSHA256': v.sha256(current), 'compilerSourceKeccak256': digest,
                       'compilerInputSHA256': hashlib.sha256(compiler_input).hexdigest(),
                       'CRLFNormalized': snapshot != compiler_input}
            linkage.need(name not in sources or sources[name] == binding, 'Inconsistent source binding.')
            sources[name] = binding
        template = linkage.bytecode(artifact['deployedBytecode']['object'])
        references = artifact['deployedBytecode'].get('immutableReferences', {})
        runtime, patches = linkage.patch_runtime(template, references, declarations,
                                                linkage.expected_immutables(module, inputs, manifest['modules']))
        rows.append({'name': module, 'address': manifest['modules'][module],
                     'expectedRuntime': runtime, 'immutables': patches,
                     'artifact': str(path.relative_to(ROOT)), 'artifactSHA256': v.sha256(path),
                     'buildInfo': str(build_path.relative_to(ROOT)), 'buildInfoSHA256': v.sha256(build_path),
                     'expectedRuntimeKeccak256': '0x' + keccak(runtime).hex()})
    return rows, sources


def role_history(deployment_record, rpc, checks, inputs, manifest):
    """Replay all three AccessControl event types from canonical CREATE anchors."""
    names = history.expected_roles(inputs, manifest['modules'])
    targets = {manifest['modules'][name]: name for name in names}
    topics = {local_encoder('keccak', event): kind for kind, event in history.EVENTS.items()}
    begin, end = manifest['deploymentFromBlock'], manifest['deploymentToBlock']
    logs = rpc.get('eth_getLogs', [{'address': list(targets), 'fromBlock': hex(begin),
                                  'toBlock': hex(end), 'topics': [list(topics)]}])
    linkage.need(isinstance(logs, list), 'Role history response is not a log list.')
    events = [history.normalize_log(log, topics, targets, begin, end) for log in logs]
    expected = {(module, v.ZERO_HASH if role == 'DEFAULT_ADMIN_ROLE' else local_encoder('keccak', role)):
                set(allowed) for module, roles in names.items() for role, allowed in roles.items()}
    members, admins, observed = history.reconstruct(events)
    linkage.need(set(members) <= set(expected), 'Unexpected AccessControl role appeared in deployment history.')
    transactions = deployment_record.get('transactions', [])
    anchors = []
    for module in names:
        address = manifest['modules'][module]
        matching = [row for row in transactions
                    if row.get('to') is None
                    and (row.get('receipt', {}).get('contractAddress') or '').lower() == address]
        linkage.need(len(matching) == 1, 'Missing unique public CREATE evidence for ' + module)
        row = {**matching[0], 'address': address, 'hash': matching[0]['hash'].lower(),
               'input': matching[0]['input'].lower()}
        anchors.append(history.anchor_creation(rpc, module, row, inputs, topics, targets,
                                               begin, end, local_encoder))
    history.require_creation_logs(events, anchors)
    grouped = {}
    for event in events:
        grouped.setdefault(event['transactionHash'], []).append(event)
    with ThreadPoolExecutor(max_workers=8) as pool:
        hashes = list(grouped)
        receipts = list(pool.map(lambda txhash: rpc.get('eth_getTransactionReceipt', [txhash]), hashes))
    for txhash, receipt in zip(hashes, receipts):
        original = sorted(grouped[txhash], key=lambda event: event['logIndex'])
        checked = history.receipt_events(receipt, original, topics, targets, begin, end)
        linkage.need(checked == original, 'Role range query differs from complete transaction receipt.')
    role_rows = []
    for (module, role), allowed in expected.items():
        actual = members.get((module, role), set())
        role_rows.append({'module': module, 'role': role, 'expectedHolders': sorted(allowed),
                          'reconstructedHolders': sorted(actual), 'pass': actual == allowed})
        checks.equal(module + '.roleHistoryHolders.' + role, sorted(actual), sorted(allowed))
        expected_admin = local_encoder('keccak', 'GOVERNANCE_ROLE') if (
            module == 'ProtocolConfigRegistry' and role == local_encoder('keccak', 'PAUSER_ROLE')) else v.ZERO_HASH
        checks.equal(module + '.roleHistoryAdmin.' + role, admins.get((module, role), v.ZERO_HASH), expected_admin)
        for account in sorted(observed.get((module, role), set()) | allowed | {inputs['EXPECTED_DEPLOYER']}):
            checks.call(module + '.roleHistoryReadback.' + role + '.' + account,
                        manifest['modules'][module], 'hasRole(bytes32,address)', 'bool',
                        account in allowed, role, account)
    checks.flush()
    return {'events': sorted(events, key=lambda event: (event['blockNumber'], event['logIndex'])),
            'roles': role_rows, 'creationAnchors': anchors,
            'transactionReceiptsChecked': len(receipts),
            'providerCompletenessAssumption': 'Range-query completeness is cross-checked against every observed event transaction receipt.'}


def run(ctx, out=None, output=None, deployment_record=None):
    """Verify at deploymentToBlock before test funding, then save a public report."""
    out = Path(out) if out else DEFAULT_OUT
    output = Path(output) if output else HERE / 'active-deployment-verification.json'
    if output.exists():
        raise v.VerificationError('Verification evidence exists; choose a new filename.')
    report = {'schemaVersion': 1, 'status': 'INCOMPLETE_OR_FAILED', 'chainId': 97,
              'checkedAtUTC': datetime.now(timezone.utc).isoformat(),
              'scope': 'PINNED_DEPLOYMENT_STATE_AND_COMPLETE_RUNTIME',
              'creationPauseExpected': False, 'checks': [],
              'toolSHA256': v.sha256(Path(__file__)),
              'legacyStateVerifierSHA256': v.sha256(LEGACY / 'verify_deployment.py'),
              'legacyRuntimeVerifierSHA256': v.sha256(LEGACY / 'verify_runtime_linkage.py'),
              'legacyRoleVerifierSHA256': v.sha256(LEGACY / 'verify_role_history.py'),
              'limitations': ['Role history covers six fresh ATP AccessControl modules; provider log completeness remains an assumption.',
                              'Runtime includes immutable slots and complete CBOR; compiler correctness is not proven.',
                              'This report does not establish complete creation-input provenance or private key independence.']}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as handle:
        json.dump(report, handle, indent=2)
        handle.write('\n')
    original_cast = v.cast
    try:
        v.cast = local_encoder
        inputs = v.validate_inputs(ctx.document)
        manifest = v.validate_manifest(ctx.manifest)
        deployment_evidence = None
        if deployment_record is None:
            deployment_record = HERE / 'deployment-transactions.json'
        if not isinstance(deployment_record, dict):
            deployment_evidence = Path(deployment_record)
            report['deploymentEvidenceSHA256'] = v.sha256(deployment_evidence)
            deployment_record = v.load_json(deployment_evidence)
        linkage.need(deployment_record.get('chainId') == 97, 'Deployment evidence must be chain 97.')
        rpc = ReadOnlyRpc(ctx)
        rows, sources = runtime_rows(out, inputs, manifest)
        runtime_result = linkage.verify_finalized(rpc, rows, manifest['deploymentToBlock'],
                                                  manifest['deploymentToBlock'])
        report.update(runtime_result)
        report['sourceBindings'] = sources
        report['expectedRuntimes'] = [{key: value for key, value in row.items() if key != 'expectedRuntime'}
                                      for row in rows]
        block = report['block']
        checks = ActiveChecks(rpc, block, 64)
        report.update(v.external_preflight(checks, inputs, ctx.document))
        report.update(v.state_readback(checks, inputs, manifest))
        checks.flush()
        report['roleHistory'] = role_history(deployment_record, rpc, checks, inputs, manifest)
        pause_topics = ['0x' + keccak(text=event).hex() for event in ('Paused(address)', 'Unpaused(address)')]
        logs = rpc.get('eth_getLogs', [{'address': manifest['modules']['AtomCore'],
                                      'fromBlock': hex(manifest['deploymentFromBlock']),
                                      'toBlock': block['number'], 'topics': [pause_topics]}])
        checks.equal('AtomCore.noPauseOrUnpauseEventsDuringDeployment', logs, [])
        current = linkage.checked_block(rpc, block['number'])
        checks.equal('deploymentBlockStillCanonical', current, block)
        checks.equal('chainStill97', rpc.get('eth_chainId', []), '0x61')
        if deployment_evidence:
            checks.equal('deploymentEvidenceUnchanged', v.sha256(deployment_evidence), report['deploymentEvidenceSHA256'])
        report['checks'] = checks.rows
        report['rpcCalls'] = rpc.calls
        report['failedChecks'] = sum(not row['pass'] for row in checks.rows)
        if report['failedChecks']:
            raise v.VerificationError('Deployment state checks failed.')
        report['status'] = 'PASS'
    except v.VerificationError as error:
        report['error'] = str(error)
    except Exception:
        report['error'] = 'Unexpected read-only verification error; provider diagnostics suppressed.'
    finally:
        v.cast = original_cast
        output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if report['status'] != 'PASS':
        raise v.VerificationError(report['error'])
    return {'status': 'PASS', 'stateChecks': len(report['checks']),
            'runtimeChecks': len(report['runtimeChecks']), 'output': str(output)}
