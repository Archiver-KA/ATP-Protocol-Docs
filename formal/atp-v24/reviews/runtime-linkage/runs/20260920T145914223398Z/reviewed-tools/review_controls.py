"""Retain fake/local controls only; all real process and URL operations are forbidden."""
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DEPLOY = ROOT / 'deployments/bsc-testnet-v24'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    paths = [Path(__file__), *(DEPLOY / name for name in (
        'verify_runtime_linkage.py', 'test_verify_runtime_linkage.py', 'RUNTIME_LINKAGE.md',
        'verify_deployment.py', 'helper-runtime-manifest.example.json',
        'runtime-artifact-bundle.example.json', 'support/BscTestnetAuthorityWallet.sol'))]
    paths += list((ROOT / 'src').rglob('*.sol'))
    paths += [ROOT / 'lib/openzeppelin-contracts/contracts/utils/cryptography/EIP712.sol',
              ROOT / 'lib/openzeppelin-contracts/contracts/utils/ShortStrings.sol',
              DEPLOY / 'support/runs/20260920T142710045882Z/work/out/BscTestnetAuthorityWallet.sol/BscTestnetAuthorityWallet.json',
              DEPLOY / 'support/runs/20260920T142710045882Z/work/out/build-info/5b3852d2d2f54994.json']
    before = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    spec = importlib.util.spec_from_file_location('runtime_review_tests', DEPLOY / 'test_verify_runtime_linkage.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    stream = io.StringIO()
    def forbidden(*args, **kwargs):
        raise AssertionError('Real process/network operations forbidden in runtime review')
    with patch.object(subprocess, 'run', forbidden), patch.object(subprocess, 'Popen', forbidden), \
            patch.object(urllib.request, 'urlopen', forbidden):
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(module))
    after = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    out = HERE / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out / 'fake-tests.txt').write_text(stream.getvalue(), encoding='utf-8')
    source_snapshot = out / 'reviewed-tools'
    source_snapshot.mkdir()
    for path in (Path(__file__), DEPLOY / 'verify_runtime_linkage.py', DEPLOY / 'test_verify_runtime_linkage.py', DEPLOY / 'RUNTIME_LINKAGE.md'):
        (source_snapshot / path.name).write_bytes(path.read_bytes())
    evidence = {
        'status': 'LOCAL_RUNTIME_CONTROLS_MATCH' if result.wasSuccessful() and before == after else 'CONTROL_FAILURE',
        'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'inputBindingsBefore': before, 'inputBindingsAfter': after, 'inputsUnchanged': before == after,
        'python': {'path': sys.executable, 'sha256': sha(Path(sys.executable))},
        'testLogSHA256': sha(out / 'fake-tests.txt'),
        'scope': 'Fake RPC and mocked local encoders plus read-only retained support compiler artifacts; no live runtime result.',
        'realRpcCalls': 0, 'compilerInvocations': 0, 'evmInvocations': 0,
        'privateKeyReads': 0, 'signingOperations': 0, 'realEncoderInvocations': 0,
    }
    output = out / 'result.json'
    output.write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'result': str(output), 'sha256': sha(output), 'status': evidence['status'], 'tests': result.testsRun}, indent=2))
    return 0 if evidence['status'] == 'LOCAL_RUNTIME_CONTROLS_MATCH' else 1


if __name__ == '__main__':
    raise SystemExit(main())
