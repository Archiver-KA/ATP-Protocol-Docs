"""Scheduled SERIAL/offline concrete Vault witnesses; no symbolic verdict is changed.

--check-only reads/hashes inputs; --execute requires --confirm-serial-slot.
Forty-three pinned parameterless wrappers call unchanged production-import predicates.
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
TEST = 'EscrowVaultV24ConcreteReplay.t.sol'
CONTRACT = 'EscrowVaultV24ConcreteReplay'
TEST_REL = 'formal/atp-v24/source-proof-vault-replay/' + TEST
BASE_REL = 'formal/atp-v24/source-proof-vault/EscrowVaultV24SourceProof.t.sol'
BASE_SHA256 = '039ade305a0c7c2ca5e409fc6077853e9013105625c22ee422c33dfa945c3873'
SUITE = TEST_REL + ':' + CONTRACT
SOLC = Path('C:/Users/proje/AppData/Roaming/svm/0.8.24/solc-0.8.24')
PINS = {
    TEST: 'b482b74a106a76c2234e2efbcbd6eb69ea720fcf0f169cec4934d2b3c0626938',
    'cases.json': '1282793e485470388bb00fc98ea9c61e30eaec4d93eb9c164ca2799ab7a16fe5',
}
EXPECTED_TESTS = frozenset(name + '()' for name in (
    'test_DistributionPresence_00001',
    'test_DistributionPresence_00010',
    'test_DistributionPresence_00011',
    'test_DistributionPresence_00100',
    'test_DistributionPresence_00101',
    'test_DistributionPresence_00110',
    'test_DistributionPresence_00111',
    'test_DistributionPresence_01000',
    'test_DistributionPresence_01001',
    'test_DistributionPresence_01010',
    'test_DistributionPresence_01011',
    'test_DistributionPresence_01100',
    'test_DistributionPresence_01101',
    'test_DistributionPresence_01110',
    'test_DistributionPresence_01111',
    'test_DistributionPresence_10000',
    'test_DistributionPresence_10001',
    'test_DistributionPresence_10010',
    'test_DistributionPresence_10011',
    'test_DistributionPresence_10100',
    'test_DistributionPresence_10101',
    'test_DistributionPresence_10110',
    'test_DistributionPresence_10111',
    'test_DistributionPresence_11000',
    'test_DistributionPresence_11001',
    'test_DistributionPresence_11010',
    'test_DistributionPresence_11011',
    'test_DistributionPresence_11100',
    'test_DistributionPresence_11101',
    'test_DistributionPresence_11110',
    'test_DistributionPresence_11111',
    'test_MaxValueSingleton_Buyer',
    'test_MaxValueSingleton_Seller',
    'test_MaxValueSingleton_Company',
    'test_MaxValueSingleton_Ecosystem',
    'test_MaxValueSingleton_Dispute',
    'test_MaxValueAllFiveLegs',
    'test_MaxAggregateTwoAtoms_Order0',
    'test_MaxAggregateTwoAtoms_Order1',
    'test_MaxAggregateTwoAtoms_Order2',
    'test_MaxAggregateTwoAtoms_Order3',
    'test_MaxAggregateTwoAtoms_Order4',
    'test_MaxAggregateTwoAtoms_Order5',
))
SETTINGS = {'solc_version': '0.8.24', 'optimizer': True, 'optimizer_runs': 500,
            'via_ir': True, 'evm_version': 'cancun', 'bytecode_hash': 'ipfs', 'cbor_metadata': True}
ENV_ALLOW = frozenset(('PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'USERPROFILE', 'APPDATA',
                      'LOCALAPPDATA', 'PROGRAMDATA', 'COMSPEC', 'HOMEDRIVE', 'HOMEPATH',
                      'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE'))


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def json_write(path: Path, value: object) -> None:
    if not path.resolve().is_relative_to(HERE):
        raise RuntimeError('Refusing an output outside the replay directory')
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
    paths = [ROOT / 'foundry.toml', ROOT / 'remappings.txt', ROOT / BASE_REL]
    # Bind all current top-level replay code/docs except the derived preparation manifest.
    paths += [path for path in HERE.iterdir() if path.is_file()
              and path.suffix in ('.sol', '.py', '.md', '.json')
              and path.name != 'runner-preparation.json']
    paths += [path for folder in ('src', 'lib') for path in (ROOT / folder).rglob('*.sol')]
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


def verify_cases() -> dict:
    manifest = parse_json((HERE / 'cases.json').read_text(encoding='utf-8'))
    if manifest.get('baseSha256') != BASE_SHA256 or sha(ROOT / BASE_REL) != BASE_SHA256:
        raise RuntimeError('Reviewed base harness changed')
    cases = manifest.get('cases')
    if not isinstance(cases, list) or len(cases) != 43:
        raise RuntimeError('Expected exactly 43 case-manifest entries')
    # Independently reconstruct the intended cases; no eval of manifest expressions.
    expected = []
    predicate = 'check_PrincipalAndThreeFeeLegsConserve'
    for mask in range(1, 32):
        legs = [int(bool(mask & (1 << bit))) for bit in range(5)]
        expected.append({'name': 'test_DistributionPresence_' + format(mask, '05b'),
                         'predicate': predicate,
                         'args': [str(sum(legs)), str(legs[0]), str(legs[2]),
                                  str(legs[3]), str(legs[4])]})
    maximum = 'type(uint256).max'
    for index, label in enumerate(('Buyer', 'Seller', 'Company', 'Ecosystem', 'Dispute')):
        args = [maximum, '0', '0', '0', '0']
        if index == 0:
            args[1] = maximum
        elif index >= 2:
            args[index] = maximum
        expected.append({'name': 'test_MaxValueSingleton_' + label,
                         'predicate': predicate, 'args': args})
    expected.append({'name': 'test_MaxValueAllFiveLegs', 'predicate': predicate,
                     'args': [maximum, maximum + ' - 4', '1', '1', '1']})
    for order in range(6):
        expected.append({'name': 'test_MaxAggregateTwoAtoms_Order' + str(order),
                         'predicate': 'check_TwoAtomSharedLiabilityIsolation',
                         'args': [maximum + ' - 10', maximum + ' - 11', '10', '9', str(order)]})
    if cases != expected:
        raise RuntimeError('Case manifest differs from the reviewed finite domains')
    text = (HERE / TEST).read_text(encoding='utf-8')
    pattern = r'function\s+(\w+)\(\)\s+public\s*\{\s*(\w+)\((.*?)\);\s*\}'
    wrappers = re.findall(pattern, text, flags=re.S)
    declared = re.findall(r'\bfunction\s+(\w+)\s*\(', text)
    actual = [{'name': name, 'predicate': predicate,
               'args': [arg.strip() for arg in args.split(',')]}
              for name, predicate, args in wrappers]
    if len(declared) != 43 or actual != expected:
        raise RuntimeError('Each wrapper must call exactly its unchanged manifest predicate once')
    if {case['name'] + '()' for case in cases} != EXPECTED_TESTS:
        raise RuntimeError('Pinned test allowlist does not match the manifest')
    return {'status': 'READ_ONLY_CASE_REVIEW_OK', 'wrappers': 43,
            'presencePatterns': 31, 'maximumSingletons': 5, 'maximumAllFive': 1,
            'maximumTwoAtomOrders': 6, 'baseSha256': BASE_SHA256}


def preflight() -> tuple[dict, dict]:
    if os.name != 'nt':
        raise RuntimeError('This runner is prepared for native Windows Forge only')
    reject_external_config()
    for filename, expected in PINS.items():
        if sha(HERE / filename) != expected:
            raise RuntimeError('Reviewed wrapper/manifest changed: ' + filename)
    verify_cases()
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


def snapshot(input_dir: Path, solc: str, before: dict) -> dict:
    input_dir.mkdir(parents=True)
    for folder in ('_empty_src', '_empty_script'):
        (input_dir / folder).mkdir()
    for relative in before:
        if relative.endswith('.sol') and (relative.startswith(('src/', 'lib/'))
                                          or relative in (BASE_REL, TEST_REL)):
            dest = input_dir / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, dest)
    shutil.copyfile(ROOT / 'remappings.txt', input_dir / 'remappings.txt')
    compiler = Path(solc).as_posix()
    (input_dir / 'foundry.toml').write_text(f'''[profile.default]
src = "_empty_src"
test = "formal/atp-v24/source-proof-vault-replay"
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
    for relative, original_hash in before.items():
        if relative in frozen and relative != 'foundry.toml' and frozen[relative] != original_hash:
            raise RuntimeError('Frozen source differs from bound original: ' + relative)
    return frozen


def archive_tree(directory: Path, target: Path) -> dict:
    # Every input is a runner-owned absolute directory; there is no deletion or source move.
    if not directory.resolve().is_relative_to(HERE) or not target.resolve().is_relative_to(HERE):
        raise RuntimeError('Archive path escaped replay workspace')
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
               FOUNDRY_SRC=str(input_dir / '_empty_src'), FOUNDRY_TEST=str(input_dir / 'formal/atp-v24/source-proof-vault-replay'),
               FOUNDRY_SCRIPT=str(input_dir / '_empty_script'), FOUNDRY_OUT=str(work / 'out'),
               FOUNDRY_CACHE_PATH=str(work / 'cache'), FOUNDRY_SOLC=tools['solc']['path'],
               FOUNDRY_OFFLINE='true', FOUNDRY_FFI='false', DO_NOT_TRACK='1')
    return env


@contextmanager
def serial_lock():
    import msvcrt
    path = HERE / '.vault-replay-serial.lock'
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


def validate_results(result: object) -> list[dict]:
    if not isinstance(result, dict) or set(result) != {SUITE}:
        raise ValueError('Missing/extra/wrong Forge suite')
    suite = result[SUITE]
    if not isinstance(suite, dict):
        raise ValueError('Malformed Forge suite')
    rows = suite.get('test_results')
    if not isinstance(rows, dict) or set(rows) != EXPECTED_TESTS or len(rows) != 43:
        raise ValueError('Missing/extra concrete test names')
    for name, row in rows.items():
        if not isinstance(row, dict) or row.get('status') != 'Success':
            raise ValueError('Non-success test: ' + name)
    return [{'name': name, **rows[name]} for name in sorted(rows)]


def compiled_artifacts(work: Path, inputs: dict, evidence: Path) -> list[dict]:
    result = []
    for name, source in ((CONTRACT, TEST_REL), ('EscrowVault', 'src/settlement/EscrowVault.sol')):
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


def execute(timeout: int) -> int:
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    evidence = HERE / 'runs' / stamp
    evidence.mkdir(parents=True, exist_ok=False)
    work, input_dir = evidence / 'work', evidence / 'work/input'
    record = {'schema': 'atp-vault-concrete-replay-v1', 'status': 'INCOMPLETE_OR_FAILED',
              'phase': 'INITIALIZED', 'startedAtUtc': now(), 'expectedSuite': SUITE,
              'expectedTests': sorted(EXPECTED_TESTS), 'wallTimeoutSeconds': timeout,
              'problems': [], 'sourceBuildStarted': False, 'testRunStarted': False,
              'rpcCallsRequested': False, 'realKeySigningRequested': False,
              'broadcastRequested': False, 'localFixtureVmSignExpected': False,
              'globalHeavySlotConfirmedByCoordinator': True,
              'scope': '43 listed concrete Vault cases only; no formal or deployed-code claim',
              'symbolicVerdictUnchanged': True}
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
            before, tools_before = preflight()
            json_write(evidence / 'repository-before.json', before)
            json_write(evidence / 'tools-before.json', tools_before)
            for name in ('out', 'cache'):
                (work / name).mkdir(parents=True)
            input_before = snapshot(input_dir, tools_before['solc']['path'], before)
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
            command = [tools_before['forge']['path'], 'test', '--root', str(input_dir), '--offline', '--json',
                       '--threads', '1', '--match-path', TEST_REL,
                       '--match-contract', '^' + CONTRACT + '$', '--match-test', '^test_']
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
            record['tests'] = validate_results(parse_json(stdout_path.read_text(encoding='utf-8')))
            record['selectedCompiledArtifacts'] = compiled_artifacts(work, input_before, evidence)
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
        if not record['problems'] and record['phase'] == 'VALIDATED' and record.get('completedTestCount') == 43:
            record['status'] = 'CONCRETE_43_CASES_PASS'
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
    return 0 if record['status'] == 'CONCRETE_43_CASES_PASS' else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-only', action='store_true')
    mode.add_argument('--execute', action='store_true')
    parser.add_argument('--confirm-serial-slot', action='store_true')
    parser.add_argument('--timeout-seconds', type=int, default=1200)
    args = parser.parse_args()
    if not 60 <= args.timeout_seconds <= 3600:
        parser.error('timeout must be between 60 and 3600 seconds')
    if args.check_only:
        sources, tool_files = preflight()
        print(json.dumps({'status': 'READ_ONLY_CHECK_OK', 'sourceFiles': len(sources),
                          'testCount': len(EXPECTED_TESTS), 'tools': tool_files,
                          'compilerInvocations': 0, 'testInvocations': 0, 'externalSigningOperations': 0,
                          'networkOperations': 0, 'deploymentTransactions': 0}))
        return 0
    if not args.confirm_serial_slot:
        parser.error('--execute requires the coordinator-confirmed --confirm-serial-slot')
    return execute(args.timeout_seconds)


if __name__ == '__main__':
    raise SystemExit(main())
