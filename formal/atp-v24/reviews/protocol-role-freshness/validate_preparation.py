"""Fake tests + local retained CREATE/artifact revalidation; no real RPC or executable tools."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
import urllib.request
from eth_utils import keccak

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
D = ROOT / 'deployments/bsc-testnet-v24'
sys.path.insert(0, str(D))
import verify_role_history as h


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encoder(operation, value):
    if operation != 'keccak':
        raise AssertionError('Only pure Python Keccak allowed in preparation')
    raw = bytes.fromhex(value[2:]) if value.startswith('0x') else value.encode()
    return '0x' + keccak(raw).hex()


def forbidden(*args, **kwargs):
    raise AssertionError('Real process or network access forbidden in preparation')


def main():
    controls = [Path(__file__), D / 'verify_role_history.py', D / 'test_verify_role_history.py',
                D / 'verify_deployment.py', D / 'check_creation_inputs.py', D / 'verify_runtime_linkage.py']
    before = {str(path): sha(path) for path in controls}
    inputs = h.base.validate_inputs(h.base.load_json(D / 'public-inputs.json'))
    manifest = h.base.validate_manifest(h.base.load_json(D / 'deployment-manifest.json'))
    with patch.object(subprocess, 'run', forbidden), patch.object(subprocess, 'Popen', forbidden), \
            patch.object(urllib.request, 'urlopen', forbidden):
        evidence = h.prepare_creation_evidence(
            D / 'driver-evidence/20260920T151041333658Z-broadcast-protocol.json',
            D / 'protocol-creation-check-20260920.json', D / 'public-inputs.json',
            D / 'deployment-manifest.json', inputs, manifest, encoder)
        before.update(evidence['bindings'])
        spec = importlib.util.spec_from_file_location('role_freshness_tests', D / 'test_verify_role_history.py')
        tests = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tests)
        stream = io.StringIO()
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(tests))
    after = {path: sha(Path(path)) for path in before}
    directory = HERE / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    directory.mkdir(parents=True)
    (directory / 'tests.txt').write_text(stream.getvalue(), encoding='utf-8')
    for path in controls:
        (directory / path.name).write_bytes(path.read_bytes())
    report = {
        'status': 'LOCAL_CREATION_FRESHNESS_CONTROLS_PASS' if result.wasSuccessful() and before == after else 'FAILED',
        'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'inputBindingsBefore': before, 'inputBindingsAfter': after,
        'selectedModules': list(evidence['transactions']),
        'expectedRuntimeBytes': {name: len(code) for name, code in evidence['expectedRuntimes'].items()},
        'creationReportSHA256': evidence['creationReportSHA256'], 'creationCheckSHA256': evidence['creationCheckSHA256'],
        'testLogSHA256': sha(directory / 'tests.txt'),
        'python': {'path': sys.executable, 'sha256': sha(Path(sys.executable))},
        'realRpcCalls': 0, 'privateKeysRead': 0, 'signingOperations': 0,
        'compilerInvocations': 0, 'castInvocations': 0,
        'scope': 'Fake RPC/unit controls plus local revalidation of retained public CREATE artifacts. Existing Python Keccak dependency trusted. No live freshness/role-history PASS.'
    }
    output = directory / 'result.json'
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'result': str(output), 'sha256': sha(output), 'status': report['status'],
                      'tests': result.testsRun, 'boundFiles': len(before)}, indent=2))
    return 0 if report['status'] == 'LOCAL_CREATION_FRESHNESS_CONTROLS_PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
