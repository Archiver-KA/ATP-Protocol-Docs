"""Offline replay of the retained successful archival role report. No RPC/tool calls."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from eth_utils import keccak

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
D = ROOT / 'deployments/bsc-testnet-v24'
sys.path.insert(0, str(D))
import verify_role_history as h

REPORT = D / 'protocol-role-history-20260920-publicnode.json'
EXPECTED_SHA = 'c9525229bb24b6847dd7ab26bb52d6cb9a1d77d89951ef1810e71a57f2c648e8'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hashed(text):
    return '0x' + keccak(text=text).hex()


def main():
    d = h.base.load_json(REPORT)
    controls = []
    def require(name, passed):
        controls.append({'check': name, 'matches': bool(passed)})
        if not passed: raise AssertionError(name)
    require('exact selected report SHA256', sha(REPORT) == EXPECTED_SHA)
    bindings = {str(REPORT): sha(REPORT), str(Path(__file__)): sha(Path(__file__))}
    for key, expected in d['bindings'].items():
        path = Path(key)
        if not path.is_absolute(): path = ROOT / path
        require('current public/source binding: ' + str(path), sha(path) == expected)
        bindings[str(path)] = expected
    inputs = h.base.validate_inputs(h.base.load_json(D / 'public-inputs.json'))
    manifest = h.base.validate_manifest(h.base.load_json(D / 'deployment-manifest.json'))
    names = h.expected_roles(inputs, manifest['modules'])
    targets = {manifest['modules'][name]: name for name in names}
    topics = {hashed(value): key for key, value in h.EVENTS.items()}
    require('reported exact role allowlist and event topics', d['roleNamesAndExpectedMembers'] == names and d['eventTopics'] == topics)
    require('successful default archival mode, no CREATE substitution',
            d['status'] == 'PASS_WITHIN_STATED_SCOPE' and d['freshnessEvidenceMode'] == 'HISTORICAL_CODE_ABSENCE'
            and d['historicalCodeAbsenceChecked'] is True and d['creationAnchors'] == []
            and 'creationEvidence' not in d and d['chainId'] == 97 and d['ethCallBatchSize'] == 25)
    begin = d['fromBlock']
    end, block_hash = h.validate_block(d['block'])
    h.quantity(d['block']['timestamp'])
    require('snapshot and event interval cover deployment', begin == manifest['deploymentFromBlock'] and end >= manifest['deploymentToBlock'])
    checks = {row['check']: row for row in d['checks']}
    require('177 unique successful consistent check rows', len(checks) == len(d['checks']) == 177
            and all(row['pass'] is True and row['actual'] == row['expected'] for row in checks.values()))
    required_names = set()
    def record(name, expected):
        required_names.add(name)
        row = checks.get(name)
        require('retained check: ' + name, row is not None and row['actual'] == expected and row['expected'] == expected and row['pass'] is True)
    record('AtomCore.creationPaused', True)
    for module in names:
        record(module + '.absentBeforeDeployment', '0x')
        record(module + '.codePresent', True)
    raw_events = [h.normalize_log(log, topics, targets, begin, end) for log in d['rawLogs']]
    raw_events.sort(key=lambda event: (event['blockNumber'], event['logIndex']))
    require('all36 raw logs exactly normalize to retained events', len(raw_events) == 36 and raw_events == d['events'])
    members, admins, observed = h.reconstruct(raw_events)
    # A separate direct set replay checks the final maps independently of report strings.
    replay_members, replay_admins = {}, {}
    for event in raw_events:
        key = (event['module'], event['role'])
        holders = replay_members.setdefault(key, set())
        replay_admins.setdefault(key, h.base.ZERO_HASH)
        if event['kind'] == 'grant': holders.add(event['account'])
        elif event['kind'] == 'revoke': holders.remove(event['account'])
        else: replay_admins[key] = event['newAdmin']
    require('independent role-set/admin replay agrees', replay_members == members and replay_admins == admins)
    hashes = {event['transactionHash'] for event in raw_events}
    receipts = {receipt['transactionHash'].lower(): receipt for receipt in d['receipts']}
    require('exact30 event receipt identities retained', len(receipts) == len(d['receipts']) == 30 and set(receipts) == hashes)
    for tx_hash, receipt in receipts.items():
        original = [event for event in raw_events if event['transactionHash'] == tx_hash]
        related = h.receipt_events(receipt, original, topics, targets, begin, end)
        related.sort(key=lambda event: event['logIndex'])
        require('receipt identity/full role log replay: ' + tx_hash, related == original)
        record('receiptEvents.' + tx_hash, original)
    for number, digest in sorted({(e['blockNumber'],e['blockHash']) for e in raw_events}):
        record('eventBlockCanonical.' + str(number), digest)
    expected = {(module, h.base.ZERO_HASH if role == 'DEFAULT_ADMIN_ROLE' else hashed(role)):set(accounts)
                for module, roles in names.items() for role, accounts in roles.items()}
    require('no unknown reconstructed role', not (set(members) - set(expected)))
    rows = []
    for key in sorted(expected):
        module, role = key
        allowed = expected[key]
        actual = members.get(key, set())
        require('exact reconstructed membership: ' + module + '.' + role, actual == allowed and inputs['EXPECTED_DEPLOYER'] not in actual)
        parent = hashed('GOVERNANCE_ROLE') if module == 'ProtocolConfigRegistry' and role == hashed('PAUSER_ROLE') else h.base.ZERO_HASH
        require('reconstructed admin: ' + module + '.' + role, admins.get(key, h.base.ZERO_HASH) == parent)
        record(module + '.knownRole.' + role, True)
        record(module + '.fullMembers.' + role, sorted(allowed))
        record(module + '.adminHistory.' + role, parent)
        record(module + '.adminState.' + role, parent)
        for account in sorted(observed.get(key,set()) | allowed | {inputs['EXPECTED_DEPLOYER']}):
            record(module + '.membershipState.' + role + '.' + account, account in allowed)
        rows.append({'module':module,'role':role,'expectedMembers':sorted(allowed),'reconstructedMembers':sorted(actual),'observedAccounts':sorted(observed.get(key,set()))})
    require('exact17 retained role summaries', len(rows) == 17 and rows == d['roles'])
    record('pinnedBlockStillCanonical', block_hash)
    record('chainStill97', '0x61')
    require('encoder before/after identity', d['encoderBefore'] == d['encoderAfter'])
    encoder = Path(d['encoderBefore']['path'])
    require('recorded native encoder still hash matches without invoking it', sha(encoder) == d['encoderBefore']['sha256'])
    bindings[str(encoder)] = sha(encoder)
    record('boundCastUnchanged', d['encoderBefore'])
    record('inputsAndToolUnchanged', d['bindings'])
    require('all177 check names expected, none missing or extra', required_names == set(checks))
    after = {path:sha(Path(path)) for path in bindings}
    require('all review inputs unchanged', bindings == after)
    out = HERE / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out / 'review_actual.py').write_bytes(Path(__file__).read_bytes())
    result = {'status':'RETAINED_ARCHIVAL_ROLE_EVIDENCE_MATCHES','sourceReportSHA256':EXPECTED_SHA,
              'freshnessEvidenceMode':d['freshnessEvidenceMode'],'historicalCodeAbsenceChecked':True,
              'recordedHistoricalCodeEmptyModules':6,'events':36,'receipts':30,'roleGroups':17,
              'rawSuccessfulChecks':177,'broadcasterAbsentFromAllRoleGroups':True,
              'block':d['block'],'fromBlock':begin,'checks':controls,
              'bindingsBefore':bindings,'bindingsAfter':after,'rpcRequests':0,'toolInvocations':0,
              'scope':'Offline consistency/reconstruction of retained archival-mode RPC evidence only. No fresh RPC or independent completeness/finality attestation; six module role scope only.'}
    output = out / 'result.json'
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'result':str(output),'sha256':sha(output),'status':result['status'],'checks':len(controls)},indent=2))


if __name__ == '__main__': main()
