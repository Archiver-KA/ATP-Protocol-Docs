"""Read-only/fake-only review controls; never loads credentials or invokes tools/RPC."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DEPLOY = ROOT / 'deployments/bsc-testnet-v24'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    paths = [Path(__file__), DEPLOY / 'deploy_driver.py', DEPLOY / 'test_deploy_driver.py',
             DEPLOY / 'verify_deployment.py', DEPLOY / 'test-identity-plan.json', DEPLOY / 'DEPLOY_DRIVER.md',
             DEPLOY / 'support/DeployBscTestnetAuthorityWallets.s.sol',
             DEPLOY / 'support/BscTestnetAuthorityWallet.sol', ROOT / 'script/DeployATP.s.sol',
             ROOT / 'foundry.toml', ROOT / 'remappings.txt', ROOT / '.gitignore']
    before = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    captured = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in paths}
    if {p: hashlib.sha256(b).hexdigest() for p, b in captured.items()} != before:
        raise RuntimeError('Review inputs changed during capture')
    sys.path.insert(0, str(DEPLOY))
    driver = load('deploy_driver', DEPLOY / 'deploy_driver.py')
    authored = load('test_deploy_driver', DEPLOY / 'test_deploy_driver.py')
    stream = io.StringIO()
    # Author tests use local fixtures and mocks. These guards also forbid any accidental
    # real credential read, signing, subprocess, URL open or sleep in this review.
    def forbidden(*args, **kwargs):
        raise AssertionError('Forbidden real execution in fake-only review')
    with patch.object(driver, 'credentials', forbidden), \
            patch.object(driver, 'derive_broadcaster', forbidden), \
            patch.object(driver.subprocess, 'run', forbidden), \
            patch.object(driver.subprocess, 'Popen', forbidden), \
            patch.object(driver.base.urllib.request, 'urlopen', forbidden), \
            patch.object(driver.time, 'sleep', forbidden):
        tests = unittest.defaultTestLoader.loadTestsFromModule(authored)
        outcome = unittest.TextTestRunner(stream=stream, verbosity=2).run(tests)
        controls = []
        def check(name, matches):
            controls.append({'check': name, 'matches': bool(matches)})
        fixture = authored.DriverBoundaries()
        for field in ('from', 'to', 'contractAddress'):
            row, _, receipt, _, rpc = fixture.receipt_fixture()
            del receipt[field]
            try:
                driver.confirmed_receipts(rpc, [row], timeout=0)
                rejected = False
            except driver.Stop:
                rejected = True
            check('missing receipt identity rejected: ' + field, rejected)
        row, _, _, _, rpc = fixture.receipt_fixture()
        original = rpc.get
        rpc.get = lambda method, params: '0x38' if method == 'eth_chainId' else original(method, params)
        try:
            driver.confirmed_receipts(rpc, [row], timeout=0)
            rejected = False
        except driver.Stop:
            rejected = True
        check('chain change at final receipt acceptance rejected', rejected)
        row, _, _, _, rpc = fixture.receipt_fixture()
        original = rpc.get
        def below(method, params):
            response = original(method, params)
            return {**response, 'number': '0x63'} if method == 'eth_getBlockByNumber' and params[0] == 'finalized' else response
        rpc.get = below
        try:
            driver.confirmed_receipts(rpc, [row], timeout=0)
            rejected = False
        except driver.Stop:
            rejected = True
        check('finality below receipt height rejected at zero timeout', rejected)
        command = driver.forge_command(authored.plan(), Path('frozen-input'), 10, True)
        check('legacy and no-storage-caching explicitly selected', '--legacy' in command and '--no-storage-caching' in command)
        check('read RPC allowlist excludes every send/sign operation',
              not any('send' in name.lower() or 'sign' in name.lower() for name in driver.ReadRpc.ALLOWED))

        # These controls record the two review hardenings without pretending an accepted
        # inconsistent fixture is a successful rejection. Later fixed revisions can rerun.
        pending = []
        row, _, receipt, _, rpc = fixture.receipt_fixture()
        receipt['effectiveGasPrice'] = '0x0'
        try:
            driver.confirmed_receipts(rpc, [row], timeout=0)
            rejects_lower = False
        except driver.Stop:
            rejects_lower = True
        pending.append({'check': 'legacy receipt lower effectiveGasPrice rejected', 'fixed': rejects_lower})
        with tempfile.TemporaryDirectory() as folder:
            private = Path(folder)
            run = private / 'prepared-fixture'
            plan = {'runId': run.name, 'stage': 'helpers', 'target': driver.TARGETS['helpers'],
                    'chainId': 97, 'broadcaster': driver.BROADCASTER, 'owner': driver.OWNER,
                    'publicInputsPath': '.audit-tools/secret-shaped-fixture.env'}
            class ReachedInventory(Exception):
                pass
            with patch.object(driver, 'PRIVATE', private), patch.object(driver, 'check_context'), \
                    patch.object(driver.base, 'load_json', return_value=plan), \
                    patch.object(driver, 'repository_paths', side_effect=ReachedInventory):
                try:
                    driver.validate_plan(run)
                    rejects_before_inventory = False
                except driver.Stop:
                    rejects_before_inventory = True
                except ReachedInventory:
                    rejects_before_inventory = False
            pending.append({'check': 'malformed helper input path rejected before inventory', 'fixed': rejects_before_inventory})
    after = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    stable = before == after
    result = {
        'status': 'SCOPED_FAKE_CONTROLS_COMPLETE' if outcome.wasSuccessful() and all(c['matches'] for c in controls) and stable else 'REVIEW_CONTROLS_FAILED',
        'scope': 'Deployment coordinator local acceptance controls only; no simulation, signed transaction, RPC, compiler, source/runtime equivalence or broad security certification.',
        'authorTests': {'count': outcome.testsRun, 'successful': outcome.wasSuccessful(),
                        'failures': len(outcome.failures), 'errors': len(outcome.errors)},
        'independentControls': controls, 'reviewHardenings': pending,
        'inputBindingsBefore': before, 'inputBindingsAfter': after, 'inputsUnchanged': stable,
        'python': {'path': sys.executable, 'sha256': sha(Path(sys.executable))},
        'credentialReads': 0, 'signingOperations': 0, 'rpcRequests': 0, 'compilerInvocations': 0,
        'toolInvocations': 0,
    }
    out = HERE / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    for path, content in captured.items():
        target = out / 'review-inputs' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    (out / 'fake-tests.txt').write_text(stream.getvalue(), encoding='utf-8')
    result['fakeTestLogSHA256'] = sha(out / 'fake-tests.txt')
    result_path = out / 'result.json'
    result_path.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'result': str(result_path), 'sha256': sha(result_path),
                      'status': result['status'], 'tests': outcome.testsRun,
                      'controls': len(controls), 'hardenings': pending}, indent=2))
    return 0 if result['status'] == 'SCOPED_FAKE_CONTROLS_COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
