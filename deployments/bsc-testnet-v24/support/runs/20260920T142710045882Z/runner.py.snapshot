"""Scheduled SERIAL/offline native Forge tests: wallet12, optionally wallet12 + script8.

Default actions are never implicit: --check-only reads/hashes inputs, while --execute additionally
requires --confirm-serial-slot. --include-deployment-script compiles/tests script guards only;
no script run(), RPC, broadcast, keystore or external signing is used.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WALLET = 'BscTestnetAuthorityWallet.sol'
TEST = 'BscTestnetAuthorityWallet.t.sol'
SUITE = 'support/BscTestnetAuthorityWallet.t.sol:BscTestnetAuthorityWalletTest'
DEPLOY_SCRIPT = 'DeployBscTestnetAuthorityWallets.s.sol'
DEPLOY_TEST = 'DeployBscTestnetAuthorityWallets.t.sol'
DEPLOY_SUITE = 'support/' + DEPLOY_TEST + ':DeployBscTestnetAuthorityWalletsTest'
SOLC = Path('C:/Users/proje/AppData/Roaming/svm/0.8.24/solc-0.8.24')
PINS = {
    WALLET: '39bb1e7dc3955ed9d842ab00c53e5287547f7f3b61e5695b59f1bf13aa19fe8b',
    TEST: '8ce2e0eb80dfd48163b57536fff2ba5d6b0b150448fb36bd21f1cfeb6ad87fbd',
    DEPLOY_SCRIPT: '2f80d5619b5ca080d52a7abe04d62e789d156ad61f84900184dc75ca1e4a4ef7',
    DEPLOY_TEST: 'f73f37adceeedb5e35ce72af70f9db57f6e62089b1843605cb526adb950ed0e8',
}
EXPECTED_TESTS = frozenset(name + '()' for name in (
    'test_ValidOwnerSignatureAcceptedByActualERC1271Consumer',
    'test_InvalidSignerAndAlteredDigestAreRejected',
    'test_MalformedLengthInvalidVAndHighSAreRejectedWithoutRevert',
    'test_UnauthorizedExecuteCannotReachTarget',
    'test_OwnerExecutePreservesWalletCallerIdentityReturnDataAndValue',
    'test_TargetRevertBytesArePreservedExactly',
    'test_EmptyTargetRevertIsNotReplacedOrSwallowed',
    'test_ExecuteRejectsNonContractDestination',
    'test_PlainNativeDepositAndOwnerRecoveryWithEmptyCalldata',
    'test_AttachedValueCanFundExplicitExecution',
    'test_ConstructorRejectsZeroAndDeployedContractOwner',
    'test_ConstructorRejectsEthereumAndBscMainnet',
))
DEPLOY_EXPECTED_TESTS = frozenset(name + '()' for name in (
    'test_MatchingPublicExecutionContextAccepted',
    'test_RejectsExpectedChainOtherThan97',
    'test_RejectsActualEthereumAndBscMainnet',
    'test_RejectsZeroOrUnexpectedBroadcaster',
    'test_RejectsZeroAndContractOwnerWithoutCreatingWallets',
    'test_RejectsBroadcasterAsOwnerWithoutCreatingWallets',
    'test_ReturnsExactlyThreeDistinctWalletsWithExplicitOwner',
    'test_ReturnedWalletsEnforceOwnerAndExposeTheirOwnCaller',
))
SETTINGS = {'solc_version': '0.8.24', 'optimizer': True, 'optimizer_runs': 500,
            'via_ir': True, 'evm_version': 'cancun', 'bytecode_hash': 'ipfs', 'cbor_metadata': True}
ENV_ALLOW = frozenset(('PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'USERPROFILE', 'APPDATA',
                      'LOCALAPPDATA', 'PROGRAMDATA', 'COMSPEC', 'HOMEDRIVE', 'HOMEPATH',
                      'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE'))


def expected_suites(include_deployment_script: bool = False) -> dict[str, frozenset[str]]:
    result = {SUITE: EXPECTED_TESTS}
    if include_deployment_script:
        result[DEPLOY_SUITE] = DEPLOY_EXPECTED_TESTS
    return result


def selected_sources(include_deployment_script: bool = False) -> tuple[str, ...]:
    return (WALLET, TEST, DEPLOY_SCRIPT, DEPLOY_TEST) if include_deployment_script else (WALLET, TEST)


def artifact_targets(include_deployment_script: bool = False) -> tuple[tuple[str, str], ...]:
    result = ((WALLET[:-4], 'support/' + WALLET), ('BscTestnetAuthorityWalletTest', 'support/' + TEST))
    if include_deployment_script:
        result += (('DeployBscTestnetAuthorityWallets', 'support/' + DEPLOY_SCRIPT),
                   ('DeployBscTestnetAuthorityWalletsTest', 'support/' + DEPLOY_TEST))
    return result


def forge_command(forge: str, input_dir: Path, include_deployment_script: bool = False) -> list[str]:
    match_path = 'support/*.t.sol' if include_deployment_script else 'support/' + TEST
    match_contract = ('^(BscTestnetAuthorityWalletTest|DeployBscTestnetAuthorityWalletsTest)$'
                      if include_deployment_script else '^BscTestnetAuthorityWalletTest$')
    return [forge, 'test', '--root', str(input_dir), '--offline', '--json',
            '--threads', '1', '--match-path', match_path,
            '--match-contract', match_contract, '--match-test', '^test_']


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def json_write(path: Path, value: object) -> None:
    if not path.resolve().is_relative_to(HERE):
        raise RuntimeError('Refusing an output outside the support directory')
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def no_duplicates(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + str(key))
        result[key] = value
    return result


def parse_json(text: str) -> object:
    return json.loads(text, object_pairs_hook=no_duplicates)


def reject_external_config(input_dir: Path | None = None) -> None:
    # Do not open or print dotenv contents; presence is enough to reject.
    if (ROOT / '.env').exists():
        raise RuntimeError('Repository .env exists; refusing dotenv-dependent execution')
    if input_dir is not None and (input_dir / '.env').exists():
        raise RuntimeError('Unexpected .env inside frozen inputs')
    profile = os.environ.get('USERPROFILE')
    if profile and (Path(profile) / '.foundry/foundry.toml').exists():
        raise RuntimeError('User global Foundry configuration exists; refusing unbound overrides')


def source_bindings() -> dict[str, str]:
    paths = [ROOT / 'foundry.toml', ROOT / 'remappings.txt']
    # Include newly added top-level support code/docs too, except this runner's derived manifest.
    paths += [path for path in HERE.iterdir() if path.is_file()
              and path.suffix in ('.sol', '.py', '.md', '.json')
              and path.name != 'runner-preparation.json']
    paths += list((ROOT / 'lib').rglob('*.sol'))
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise RuntimeError('Unexpected source symlink or external source: ' + str(path))
    return {path.relative_to(ROOT).as_posix(): sha(path) for path in sorted(set(paths))}


def tool_bindings() -> dict:
    forge_location = shutil.which('forge')
    if not forge_location:
        raise RuntimeError('Local Forge not found')
    paths = {'forge': Path(forge_location), 'solc': SOLC, 'python': Path(sys.executable)}
    result = {}
    for name, path in paths.items():
        if not path.is_file() or path.is_symlink():
            raise RuntimeError('Missing/indirect local tool: ' + str(path))
        result[name] = {'path': str(path.resolve()), 'sha256': sha(path)}
    return result


def preflight(include_deployment_script: bool = False) -> tuple[dict, dict]:
    if os.name != 'nt':
        raise RuntimeError('This runner is prepared for native Windows Forge only')
    reject_external_config()
    for filename in selected_sources(include_deployment_script):
        if sha(HERE / filename) != PINS[filename]:
            raise RuntimeError('Reviewed selected source changed: ' + filename)
    for suite, expected in expected_suites(include_deployment_script).items():
        filename = suite.split(':', 1)[0].removeprefix('support/')
        declared = re.findall(r'^\s*function\s+(test\w*)\(\)', (HERE / filename).read_text(), re.M)
        if len(declared) != len(expected) or {name + '()' for name in declared} != expected:
            raise RuntimeError('Unexpected parameterless test functions in ' + filename)
    actual = tomllib.loads((ROOT / 'foundry.toml').read_text())['profile']['default']
    if {name: actual.get(name) for name in SETTINGS} != SETTINGS:
        raise RuntimeError('Repository compiler settings differ from this reviewed lane')
    return source_bindings(), tool_bindings()


def files_manifest(directory: Path) -> dict[str, str]:
    result = {}
    for path in sorted(directory.rglob('*')):
        if path.is_symlink():
            raise RuntimeError('Unexpected symlink in run files: ' + str(path))
        if path.is_file():
            result[path.relative_to(directory).as_posix()] = sha(path)
    return result


def snapshot(input_dir: Path, solc: str, before: dict, include_deployment_script: bool = False) -> dict:
    (input_dir / 'support').mkdir(parents=True)
    for folder in ('_empty_src', '_empty_script'):
        (input_dir / folder).mkdir()
    for relative in before:
        if relative.startswith('lib/') and relative.endswith('.sol'):
            dest = input_dir / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, dest)
    for filename in selected_sources(include_deployment_script):
        shutil.copyfile(HERE / filename, input_dir / 'support' / filename)
    shutil.copyfile(ROOT / 'remappings.txt', input_dir / 'remappings.txt')
    compiler = Path(solc).as_posix()
    (input_dir / 'foundry.toml').write_text(f'''[profile.default]
src = "_empty_src"
test = "support"
script = "_empty_script"
out = "../out"
cache_path = "../cache"
libs = ["lib"]
solc = "{compiler}"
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
''', encoding='utf-8')
    if source_bindings() != before:
        raise RuntimeError('Repository inputs changed during snapshot')
    frozen = files_manifest(input_dir)
    for filename in selected_sources(include_deployment_script):
        original = (HERE / filename).relative_to(ROOT).as_posix()
        if frozen.get('support/' + filename) != before[original]:
            raise RuntimeError('Staged source differs from bound original: ' + filename)
    return frozen


def archive_tree(directory: Path, target: Path) -> dict:
    # Every input is a runner-owned absolute directory; there is no deletion or source move.
    if not directory.resolve().is_relative_to(HERE) or not target.resolve().is_relative_to(HERE):
        raise RuntimeError('Archive path escaped support workspace')
    with target.open('wb') as raw:
        with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w') as archive:
                for path in sorted(directory.rglob('*')):
                    if path.is_symlink():
                        raise RuntimeError('Refusing archive symlink: ' + str(path))
                    if path.is_file():
                        info = archive.gettarinfo(str(path), arcname=path.relative_to(directory).as_posix())
                        info.uid = info.gid = info.mtime = 0
                        info.uname = info.gname = ''
                        with path.open('rb') as stream:
                            archive.addfile(info, stream)
    return {'file': target.name, 'sha256': sha(target), 'bytes': target.stat().st_size}


def environment(work: Path, input_dir: Path, tools: dict) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key.upper() in ENV_ALLOW}
    env.update(FOUNDRY_PROFILE='default', FOUNDRY_CONFIG=str(input_dir / 'foundry.toml'),
               FOUNDRY_SRC=str(input_dir / '_empty_src'), FOUNDRY_TEST=str(input_dir / 'support'),
               FOUNDRY_SCRIPT=str(input_dir / '_empty_script'), FOUNDRY_OUT=str(work / 'out'),
               FOUNDRY_CACHE_PATH=str(work / 'cache'), FOUNDRY_SOLC=tools['solc']['path'],
               FOUNDRY_OFFLINE='true', FOUNDRY_FFI='false', DO_NOT_TRACK='1')
    return env


@contextmanager
def serial_lock():
    import msvcrt
    path = HERE / '.wallet-tests-serial.lock'
    with path.open('a+b') as stream:
        if path.stat().st_size == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def validate_results(result: object, include_deployment_script: bool = False) -> list[dict]:
    suites = expected_suites(include_deployment_script)
    if not isinstance(result, dict) or set(result) != set(suites):
        raise ValueError('Missing/extra/wrong Forge suite')
    tests = []
    for suite_name, expected in suites.items():
        suite = result[suite_name]
        if not isinstance(suite, dict):
            raise ValueError('Malformed Forge suite: ' + suite_name)
        rows = suite.get('test_results')
        if not isinstance(rows, dict) or set(rows) != expected or len(rows) != len(expected):
            raise ValueError('Missing/extra concrete test names: ' + suite_name)
        for name, row in rows.items():
            if not isinstance(row, dict) or row.get('status') != 'Success':
                raise ValueError('Non-success test: ' + name)
        tests.extend({**rows[name], 'suite': suite_name, 'name': name} for name in sorted(rows))
    return tests


def compiled_artifacts(work: Path, inputs: dict, evidence: Path,
                       include_deployment_script: bool = False) -> list[dict]:
    result = []
    for name, source in artifact_targets(include_deployment_script):
        paths = list((work / 'out').glob('*/' + name + '.json'))
        if len(paths) != 1:
            raise ValueError('Missing/ambiguous compiled artifact: ' + name)
        raw = paths[0].read_bytes()
        artifact = parse_json(raw.decode('utf-8'))
        metadata = parse_json(artifact['rawMetadata'])
        if metadata['compiler']['version'] != '0.8.24+commit.e11b9ed9':
            raise ValueError('Unexpected compiler version: ' + name)
        settings = metadata['settings']
        required = {'optimizer': {'enabled': True, 'runs': 500}, 'viaIR': True, 'evmVersion': 'cancun'}
        if any(settings.get(key) != value for key, value in required.items()):
            raise ValueError('Unexpected effective compiler settings: ' + name)
        if settings.get('metadata', {}).get('bytecodeHash') != 'ipfs' or settings.get('metadata', {}).get('appendCBOR') is False:
            raise ValueError('Unexpected metadata bytecode binding: ' + name)
        if settings.get('compilationTarget') != {source: name}:
            raise ValueError('Unexpected compilation target: ' + name)
        compiled_sources = metadata.get('sources')
        if not isinstance(compiled_sources, dict) or not compiled_sources or not set(compiled_sources).issubset(inputs):
            raise ValueError('Compiler imported a source outside frozen inputs: ' + name)
        if not artifact.get('bytecode', {}).get('object') or not artifact.get('deployedBytecode', {}).get('object'):
            raise ValueError('Missing compiled creation/runtime bytecode: ' + name)
        target = evidence / (name + '.json.gz')
        target.write_bytes(gzip.compress(raw, mtime=0))
        result.append({'file': target.name, 'sha256': sha(target),
                       'uncompressedSha256': hashlib.sha256(raw).hexdigest(),
                       'compiler': metadata['compiler'], 'settings': settings,
                       'compiledSourceNames': sorted(compiled_sources)})
    return result


def terminate_tree(process: subprocess.Popen, evidence: Path) -> None:
    if process.poll() is not None:
        return
    taskkill = Path(os.environ['SYSTEMROOT']) / 'System32/taskkill.exe'
    command = [str(taskkill), '/PID', str(process.pid), '/T', '/F']
    stopped = subprocess.run(command, capture_output=True, text=True, timeout=30)
    json_write(evidence / 'termination.json', {'command': command, 'exitCode': stopped.returncode,
                                            'stdout': stopped.stdout, 'stderr': stopped.stderr})
    if stopped.returncode != 0 and process.poll() is None:
        process.kill()
    process.wait(timeout=30)


def execute(timeout: int, include_deployment_script: bool = False) -> int:
    suites = expected_suites(include_deployment_script)
    expected_count = sum(len(names) for names in suites.values())
    pass_status = 'CONCRETE_20_TESTS_PASS' if include_deployment_script else 'CONCRETE_12_TESTS_PASS'
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    evidence = HERE / 'runs' / stamp
    evidence.mkdir(parents=True, exist_ok=False)
    work, input_dir = evidence / 'work', evidence / 'work/input'
    record = {'schema': 'atp-testnet-wallet-concrete-tests-v2', 'status': 'INCOMPLETE_OR_FAILED',
              'phase': 'INITIALIZED', 'startedAtUtc': now(),
              'includeDeploymentScript': include_deployment_script,
              'expectedSuites': {suite: sorted(names) for suite, names in suites.items()},
              'expectedTestCount': expected_count, 'selectedSourcePins': {
                  name: PINS[name] for name in selected_sources(include_deployment_script)},
              'wallTimeoutSeconds': timeout,
              'problems': [], 'sourceBuildStarted': False, 'testRunStarted': False,
              'rpcCallsRequested': False, 'realKeySigningRequested': False,
              'broadcastRequested': False, 'localFixtureVmSignExpected': True,
              'globalHeavySlotConfirmedByCoordinator': True,
              'scope': 'Selected concrete wallet/script-guard tests; no formal or deployed-code claim',
              'scriptRunEntryPointInvoked': False}
    # A hard process crash leaves a failed/incomplete marker, never a provisional PASS.
    json_write(evidence / 'result.json', record)
    shutil.copyfile(__file__, evidence / 'runner.py.snapshot')
    process = None
    before = tools_before = input_before = None
    began = time.monotonic()
    stdout_path, stderr_path = evidence / 'stdout.json', evidence / 'stderr.log'
    stdout_path.write_bytes(b'')
    stderr_path.write_bytes(b'')
    try:
        with serial_lock():
            before, tools_before = preflight(include_deployment_script)
            json_write(evidence / 'repository-before.json', before)
            json_write(evidence / 'tools-before.json', tools_before)
            for name in ('out', 'cache'):
                (work / name).mkdir(parents=True)
            input_before = snapshot(input_dir, tools_before['solc']['path'], before, include_deployment_script)
            json_write(evidence / 'frozen-input-before.json', input_before)
            record['inputArchive'] = archive_tree(input_dir, evidence / 'frozen-input.tar.gz')
            env = environment(work, input_dir, tools_before)
            json_write(evidence / 'environment.json', {'retainedNames': sorted(key for key in env if key.upper() in ENV_ALLOW),
                                                       'overrides': {key: value for key, value in env.items() if key.startswith('FOUNDRY_') or key == 'DO_NOT_TRACK'},
                                                       'rpcAndSignerEnvironmentRemoved': True,
                                                       'osNetworkNamespace': False})
            versions = {}
            for name in ('forge', 'solc'):
                command = [tools_before[name]['path'], '--version']
                version = subprocess.run(command, cwd=input_dir, env=env, capture_output=True, text=True, timeout=30)
                versions[name] = {'command': command, 'exitCode': version.returncode,
                                  'stdout': version.stdout, 'stderr': version.stderr}
                if version.returncode != 0:
                    raise RuntimeError(name + ' version probe failed')
            versions['python'] = sys.version
            json_write(evidence / 'versions.json', versions)
            reject_external_config(input_dir)
            if before != source_bindings() or tools_before != tool_bindings() or input_before != files_manifest(input_dir):
                raise RuntimeError('Input/tool changed before execution')
            command = forge_command(tools_before['forge']['path'], input_dir, include_deployment_script)
            record.update(command=command, phase='EXECUTING', sourceBuildStarted=True, testRunStarted=True)
            json_write(evidence / 'result.json', record)
            with stdout_path.open('wb') as stdout, stderr_path.open('wb') as stderr:
                process = subprocess.Popen(command, cwd=input_dir, env=env, stdout=stdout, stderr=stderr,
                                           creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
                record['pid'] = process.pid
                json_write(evidence / 'result.json', record)
                print(json.dumps({'phase': 'EXECUTING', 'pid': process.pid, 'evidence': str(evidence)}), flush=True)
                try:
                    record['processExitCode'] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    record['wallTimeout'] = True
                    terminate_tree(process, evidence)
                    raise RuntimeError('Forge wall-clock timeout; child process tree terminated')
            if record['processExitCode'] != 0:
                raise RuntimeError('Forge exit ' + str(record['processExitCode']))
            record['tests'] = validate_results(parse_json(stdout_path.read_text(encoding='utf-8')), include_deployment_script)
            record['selectedCompiledArtifacts'] = compiled_artifacts(work, input_before, evidence, include_deployment_script)
            record['completedTestCount'] = len(record['tests'])
            record['phase'] = 'VALIDATED'
    except (Exception, KeyboardInterrupt) as error:
        record['problems'].append(type(error).__name__ + ': ' + str(error))
    finally:
        if process is not None and process.poll() is None:
            try:
                terminate_tree(process, evidence)
            except Exception as error:
                record['problems'].append('Process-tree cleanup failed: ' + repr(error))
        for label, before_value, readback, filename in (
            ('repository', before, source_bindings, 'repository-after.json'),
            ('tools', tools_before, tool_bindings, 'tools-after.json'),
            ('frozen input', input_before, lambda: files_manifest(input_dir), 'frozen-input-after.json'),
        ):
            if before_value is not None:
                try:
                    after_value = readback()
                    json_write(evidence / filename, after_value)
                    if before_value != after_value:
                        record['problems'].append(label + ' changed during execution')
                except Exception as error:
                    record['problems'].append(label + ' readback failed: ' + repr(error))
        try:
            reject_external_config(input_dir if input_dir.exists() else None)
            if work.exists():
                # Includes all compiler artifacts/build-info, cache and exact staged sources.
                record['workArchive'] = archive_tree(work, evidence / 'work-artifacts.tar.gz')
            record['stdoutSha256'] = sha(stdout_path)
            record['stderrSha256'] = sha(stderr_path)
        except Exception as error:
            record['problems'].append('Evidence finalization failed: ' + repr(error))
        record.update(endedAtUtc=now(), seconds=round(time.monotonic() - began, 3))
        if not record['problems'] and record['phase'] == 'VALIDATED' and record.get('completedTestCount') == expected_count:
            record['status'] = pass_status
        else:
            record['status'] = 'INCOMPLETE_OR_FAILED'
        record['phase'] = 'FINISHED'
        # Publish the binding before committing PASS. A crash between these writes leaves the
        # previous INCOMPLETE result (and a detectable hash mismatch), never an unbound PASS.
        try:
            result_text = json.dumps(record, indent=2) + '\n'
            artifacts = {path.name: sha(path) for path in sorted(evidence.iterdir()) if path.is_file()
                         and path.name not in ('artifact-hashes.json', 'result.json')}
            artifacts['result.json'] = hashlib.sha256(result_text.encode('utf-8')).hexdigest()
            json_write(evidence / 'artifact-hashes.json', artifacts)
            (evidence / 'result.json').write_text(result_text, encoding='utf-8', newline='')
        except Exception as error:
            record['status'] = 'INCOMPLETE_OR_FAILED'
            record['problems'].append('Result/artifact binding failed: ' + repr(error))
            json_write(evidence / 'result.json', record)
    print(json.dumps({'status': record['status'], 'result': str(evidence / 'result.json'),
                      'problems': record['problems']}), flush=True)
    return 0 if record['status'] == pass_status else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-only', action='store_true')
    mode.add_argument('--execute', action='store_true')
    parser.add_argument('--confirm-serial-slot', action='store_true')
    parser.add_argument('--include-deployment-script', action='store_true',
                        help='Require wallet12 plus script8: exact two suites and twenty Success results')
    parser.add_argument('--timeout-seconds', type=int, default=1200)
    args = parser.parse_args()
    if not 60 <= args.timeout_seconds <= 3600:
        parser.error('timeout must be between 60 and 3600 seconds')
    if args.check_only:
        sources, tool_files = preflight(args.include_deployment_script)
        print(json.dumps({'status': 'READ_ONLY_CHECK_OK', 'sourceFiles': len(sources),
                          'includeDeploymentScript': args.include_deployment_script,
                          'suiteCount': len(expected_suites(args.include_deployment_script)),
                          'testCount': sum(len(names) for names in expected_suites(args.include_deployment_script).values()),
                          'selectedSourceFiles': list(selected_sources(args.include_deployment_script)), 'tools': tool_files,
                          'compilerInvocations': 0, 'testInvocations': 0, 'externalSigningOperations': 0,
                          'networkOperations': 0, 'deploymentTransactions': 0}))
        return 0
    if not args.confirm_serial_slot:
        parser.error('--execute requires the coordinator-confirmed --confirm-serial-slot')
    return execute(args.timeout_seconds, args.include_deployment_script)


if __name__ == '__main__':
    raise SystemExit(main())
