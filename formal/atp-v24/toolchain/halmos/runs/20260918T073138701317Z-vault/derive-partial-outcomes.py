"""Read preserved terminal evidence; never promote this interrupted run to a proof."""
import hashlib
import json
import re
from pathlib import Path

run = Path(__file__).resolve().parent
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
original = json.loads((run / 'artifact-hashes.json').read_text())
for name, expected in original.items():
    assert digest(run / name) == expected, name
saved = run / 'artifact-hashes-at-process-completion.json'
assert not saved.exists()
saved.write_bytes((run / 'artifact-hashes.json').read_bytes())
raw = (run / 'raw-output.txt').read_text(encoding='utf-8')
plain = re.sub(r'\x1b\[[0-9;]*m', '', raw)
observed = {}
for line in plain.splitlines():
    match = re.match(r'\[(PASS|FAIL|TIMEOUT|ERROR)\] (check_\w+)\(', line)
    if match:
        assert match[2] not in observed
        observed[match[2]] = {'rawVerdict': match[1], 'rawLineWithoutAnsi': line}
config = json.loads((run / 'run-config.json').read_text())
witness = json.loads((run / 'witnesses/report.json').read_text())
by_name = {name.split('(')[0]: row for name, row in witness['checks'].items()}
rows = []
for name in config['expectedChecks']:
    row = {'name': name, **observed.get(name, {'rawVerdict': 'NO_COMPLETED_VERDICT'})}
    row['normalModelSatObserved'] = by_name.get(name, {}).get('satWitness', False)
    row['observedEndpoints'] = by_name.get(name, {}).get('endpointCounts')
    if name not in observed:
        row['executionObservation'] = 'STARTED_BUT_INTERRUPTED' if name in by_name else 'NOT_OBSERVED'
    rows.append(row)
summary = {
    'status': 'INCOMPLETE_OR_FAILED', 'wholeRunPass': False,
    'rawEvidenceOnly': True, 'normalWitnessDoesNotImplyAssertionPass': True,
    'processExitCode': 124, 'halmosExitCode': 143, 'wallTimeoutSeconds': 3600,
    'checks': rows, 'rawOutputSha256': digest(run / 'raw-output.txt'),
    'resultJsonSha256': digest(run / 'result.json'),
    'witnessReportSha256': digest(run / 'witnesses/report.json'),
    'limitation': 'SIGTERM flushed nine PASS lines and one TIMEOUT line. The in-progress contract has no suite in Halmos JSON; no complete per-function structured TestResult survives for this run.',
}
(run / 'partial-outcomes.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
artifacts = {p.relative_to(run).as_posix(): digest(p) for p in sorted(run.rglob('*'))
             if p.is_file() and p.name != 'artifact-hashes.json'}
(run / 'artifact-hashes.json').write_text(json.dumps(artifacts, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'status': summary['status'], 'rawVerdicts': {k: sum(x['rawVerdict'] == k for x in rows) for k in ('PASS', 'TIMEOUT', 'NO_COMPLETED_VERDICT')}, 'artifactCount': len(artifacts)}))
