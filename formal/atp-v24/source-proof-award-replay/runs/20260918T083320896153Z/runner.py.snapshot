"""Serial offline concrete replay; never changes the retained symbolic verdict.

Only --check-only is read-only. Execution requires --confirm-serial-slot and has a
finite wall timeout. Initial/failure evidence never claims the finite cases passed.
"""
from datetime import datetime, timezone
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOLC = Path('C:/Users/proje/AppData/Roaming/svm/0.8.24/solc-0.8.24')
BASE = HERE.parent / 'source-proof-award/ArbitrationAwardAuthoritySourceProof.t.sol'
BASE_SHA256 = '531268db6a1144c62e5950f6c555bb0cce77c4ca44d3a187cab912cdc9b81bbc'
TEST_FILE = 'ArbitrationAwardAuthorityConcreteReplay.t.sol'
SUITE = 'formal/atp-v24/source-proof-award-replay/' + TEST_FILE + ':ArbitrationAwardAuthorityConcreteReplay'
EXPECTED_TESTS = frozenset({
    'test_ReportedZeroSuffixWithZeroDigest()', 'test_All256SuffixesWithZeroDigest()',
    'test_All256SuffixesWithMaxDigest()', 'test_All256SuffixesWithNamedDigest()',
})
ENV_ALLOW = frozenset({
    'PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'USERPROFILE', 'APPDATA',
    'LOCALAPPDATA', 'PROGRAMDATA', 'COMSPEC', 'HOMEDRIVE', 'HOMEPATH',
    'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE',
})


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8', newline='')


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + str(key))
        result[key] = value
    return result


def parse_json(text):
    return json.loads(text, object_pairs_hook=no_duplicates)


def validate_results(result):
    if not isinstance(result, dict) or set(result) != {SUITE}:
        raise ValueError('Unexpected/missing concrete suite')
    suite = result[SUITE]
    rows = suite.get('test_results') if isinstance(suite, dict) else None
    if not isinstance(rows, dict) or set(rows) != EXPECTED_TESTS or len(rows) != 4:
        raise ValueError('Unexpected/missing concrete tests')
    for name, row in rows.items():
        if not isinstance(row, dict) or row.get('status') != 'Success':
            raise ValueError('Non-success test: ' + name)
    return [{'suite': SUITE, 'name': name, **rows[name]} for name in sorted(rows)]


def reject_external_config():
    # Presence only: never read or print dotenv contents.
    if (ROOT / '.env').exists():
        raise RuntimeError('Repository .env exists; refusing dotenv-dependent execution')
    profile = os.environ.get('USERPROFILE')
    if profile and (Path(profile) / '.foundry/foundry.toml').exists():
        raise RuntimeError('User global Foundry config exists; refusing unbound overrides')


def bindings():
    paths = [ROOT / 'foundry.toml', ROOT / 'remappings.txt', Path(__file__),
             HERE / TEST_FILE, BASE]
    paths += [p for folder in ('src', 'lib') for p in (ROOT / folder).rglob('*.sol')]
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise RuntimeError('Unexpected indirect/external input: ' + str(path))
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(set(paths))}


def tool_bindings():
    forge = shutil.which('forge')
    if not forge:
        raise RuntimeError('Local Forge not found')
    paths = {'forge': Path(forge), 'solc': SOLC, 'python': Path(sys.executable)}
    result = {}
    for name, path in paths.items():
        if not path.is_file() or path.is_symlink():
            raise RuntimeError('Missing/indirect tool: ' + str(path))
        result[name] = {'path': str(path.resolve()), 'sha256': sha(path)}
    return result


def preflight():
    if os.name != 'nt':
        raise RuntimeError('This runner is prepared for native Windows Forge only')
    reject_external_config()
    if sha(BASE) != BASE_SHA256:
        raise RuntimeError('Original source-proof harness changed')
    return bindings(), tool_bindings()


def terminate_tree(process, evidence):
    if process.poll() is not None:
        return
    command = [str(Path(os.environ['SYSTEMROOT']) / 'System32/taskkill.exe'),
               '/PID', str(process.pid), '/T', '/F']
    stopped = subprocess.run(command, capture_output=True, text=True, timeout=30)
    write_json(evidence / 'termination.json', {
        'command': command, 'exitCode': stopped.returncode,
        'stdout': stopped.stdout, 'stderr': stopped.stderr})
    if stopped.returncode != 0 and process.poll() is None:
        process.kill()
    process.wait(timeout=30)


def archive_work(work, target):
    if not work.resolve().is_relative_to(HERE) or not target.resolve().is_relative_to(HERE):
        raise RuntimeError('Archive path outside replay folder')
    with target.open('wb') as raw:
        with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w') as archive:
                for path in sorted(work.rglob('*')):
                    if path.is_symlink():
                        raise RuntimeError('Unexpected work symlink')
                    if path.is_file():
                        info = archive.gettarinfo(str(path), arcname=path.relative_to(work).as_posix())
                        info.uid = info.gid = info.mtime = 0
                        info.uname = info.gname = ''
                        with path.open('rb') as source:
                            archive.addfile(info, source)
    return {'file': target.name, 'sha256': sha(target)}


def collect_artifacts(work, evidence):
    results = []
    for name in ('ArbitrationAwardAuthorityConcreteReplay', 'ArbitrationAwardAuthority'):
        paths = list((work / 'out').glob('*/' + name + '.json'))
        if len(paths) != 1:
            raise ValueError('Missing/ambiguous compiler artifact: ' + name)
        raw = paths[0].read_bytes()
        artifact = parse_json(raw.decode('utf-8'))
        metadata = parse_json(artifact['rawMetadata'])
        if metadata['compiler']['version'] != '0.8.24+commit.e11b9ed9':
            raise ValueError('Unexpected compiler version: ' + name)
        settings = metadata['settings']
        expected = {'optimizer': {'enabled': True, 'runs': 500},
                    'viaIR': True, 'evmVersion': 'cancun'}
        if any(settings.get(key) != value for key, value in expected.items()):
            raise ValueError('Unexpected compiler settings: ' + name)
        if not artifact.get('bytecode', {}).get('object') or not artifact.get('deployedBytecode', {}).get('object'):
            raise ValueError('Missing creation/runtime bytecode: ' + name)
        archive = evidence / (name + '.json.gz')
        archive.write_bytes(gzip.compress(raw, mtime=0))
        results.append({'file': archive.name, 'sha256': sha(archive),
                        'uncompressedSha256': hashlib.sha256(raw).hexdigest(),
                        'compiler': metadata['compiler'], 'settings': settings})
    return results


def execute(timeout):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    evidence = HERE / 'runs' / stamp
    evidence.mkdir(parents=True, exist_ok=False)
    work = evidence / 'work'
    record = {'schema': 'atp-award-concrete-replay-v2', 'status': 'INCOMPLETE_OR_FAILED',
              'phase': 'INITIALIZED', 'startedAtUtc': now(), 'wallTimeoutSeconds': timeout,
              'expectedSuite': SUITE, 'expectedTests': sorted(EXPECTED_TESTS), 'problems': [],
              'sourceBuildStarted': False, 'testRunStarted': False,
              'globalHeavySlotConfirmedByCoordinator': True,
              'limits': ['Concrete finite cases only; symbolic suffix verdict remains unchanged.',
                         '768 suffix/digest pairs plus reported zero suffix; not arbitrary proof bytes.',
                         'Live source tree bound before/after; not a read-only mounted build.',
                         'Local offline Forge with scrubbed environment, not OS network isolation.',
                         'No RPC, broadcast, deployed contract or external signing is used.']}
    write_json(evidence / 'result.json', record)
    before = tools_before = process = None
    began = time.monotonic()
    stdout_path, stderr_path = evidence / 'stdout.json', evidence / 'stderr.log'
    stdout_path.write_bytes(b'')
    stderr_path.write_bytes(b'')
    try:
        (evidence / 'runner.py.snapshot').write_bytes(Path(__file__).read_bytes())
        before, tools_before = preflight()
        write_json(evidence / 'sources-before.json', before)
        write_json(evidence / 'tools-before.json', tools_before)
        (work / 'empty-src').mkdir(parents=True, exist_ok=False)
        (work / 'empty-script').mkdir()
        env = {k: v for k, v in os.environ.items() if k.upper() in ENV_ALLOW}
        env.update(FOUNDRY_PROFILE='default', FOUNDRY_CONFIG=str(ROOT / 'foundry.toml'),
                   FOUNDRY_SRC=str(work / 'empty-src'),
                   FOUNDRY_TEST='formal/atp-v24/source-proof-award-replay',
                   FOUNDRY_SCRIPT=str(work / 'empty-script'), FOUNDRY_OUT=str(work / 'out'),
                   FOUNDRY_CACHE_PATH=str(work / 'cache'), FOUNDRY_OFFLINE='true',
                   FOUNDRY_FFI='false', FOUNDRY_SOLC=tools_before['solc']['path'],
                   FOUNDRY_BUILD_INFO='true', DO_NOT_TRACK='1')
        write_json(evidence / 'environment.json', {
            'retainedNames': sorted(k for k in env if k.upper() in ENV_ALLOW),
            'nonsecretOverrides': {k: v for k, v in env.items() if k.startswith('FOUNDRY_') or k == 'DO_NOT_TRACK'},
            'rpcAndSignerEnvironmentRemoved': True, 'osNetworkNamespace': False})
        versions = {}
        for name in ('forge', 'solc'):
            command = [tools_before[name]['path'], '--version']
            result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
            versions[name] = {'command': command, 'exitCode': result.returncode,
                              'stdout': result.stdout, 'stderr': result.stderr}
            if result.returncode != 0:
                raise RuntimeError(name + ' version probe failed')
        write_json(evidence / 'versions.json', versions)
        reject_external_config()
        if before != bindings() or tools_before != tool_bindings():
            raise RuntimeError('Input/tool changed before execution')
        command = [tools_before['forge']['path'], 'test', '--offline', '--skip', 'script', '--json',
                   '--threads', '1', '--match-path', 'formal/atp-v24/source-proof-award-replay/' + TEST_FILE,
                   '--match-contract', '^ArbitrationAwardAuthorityConcreteReplay$', '--match-test', '^test_']
        record.update(command=command, phase='EXECUTING', sourceBuildStarted=True, testRunStarted=True)
        write_json(evidence / 'result.json', record)
        with stdout_path.open('wb') as stdout, stderr_path.open('wb') as stderr:
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                                       creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            record['pid'] = process.pid
            write_json(evidence / 'result.json', record)
            print(json.dumps({'phase': 'EXECUTING', 'pid': process.pid, 'evidence': str(evidence)}), flush=True)
            try:
                record['exitCode'] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                record['wallTimeout'] = True
                terminate_tree(process, evidence)
                raise RuntimeError('Forge wall timeout; process tree terminated')
        if record['exitCode'] != 0:
            raise RuntimeError('Forge exit ' + str(record['exitCode']))
        record['tests'] = validate_results(parse_json(stdout_path.read_text(encoding='utf-8')))
        record['artifacts'] = collect_artifacts(work, evidence)
        record['phase'] = 'VALIDATED'
    except (Exception, KeyboardInterrupt) as error:
        record['problems'].append(type(error).__name__ + ': ' + str(error))
    finally:
        if process is not None and process.poll() is None:
            try:
                terminate_tree(process, evidence)
            except Exception as error:
                record['problems'].append('Process cleanup failed: ' + repr(error))
        for label, prior, readback in (('sources', before, bindings), ('tools', tools_before, tool_bindings)):
            if prior is not None:
                try:
                    after = readback()
                    write_json(evidence / (label + '-after.json'), after)
                    if prior != after:
                        record['problems'].append(label + ' changed during execution')
                except Exception as error:
                    record['problems'].append(label + ' readback failed: ' + repr(error))
        try:
            reject_external_config()
            if work.exists():
                record['workArchive'] = archive_work(work, evidence / 'work-artifacts.tar.gz')
            record['stdoutSha256'] = sha(stdout_path)
            record['stderrSha256'] = sha(stderr_path)
        except Exception as error:
            record['problems'].append('Evidence finalization failed: ' + repr(error))
        record.update(endedAtUtc=now(), seconds=round(time.monotonic() - began, 3))
        record['status'] = ('CONCRETE_CASES_PASS' if not record['problems']
                            and record['phase'] == 'VALIDATED' else 'INCOMPLETE_OR_FAILED')
        record['phase'] = 'FINISHED'
        try:
            result_text = json.dumps(record, indent=2) + '\n'
            hashes = {path.name: sha(path) for path in sorted(evidence.iterdir()) if path.is_file()
                      and path.name not in ('artifact-hashes.json', 'result.json')}
            hashes['result.json'] = hashlib.sha256(result_text.encode('utf-8')).hexdigest()
            write_json(evidence / 'artifact-hashes.json', hashes)
            (evidence / 'result.json').write_text(result_text, encoding='utf-8', newline='')
        except Exception as error:
            record['status'] = 'INCOMPLETE_OR_FAILED'
            record['problems'].append('Result/artifact binding failed: ' + repr(error))
            write_json(evidence / 'result.json', record)
    print(json.dumps({'status': record['status'], 'result': str(evidence / 'result.json'),
                      'problems': record['problems']}), flush=True)
    return 0 if record['status'] == 'CONCRETE_CASES_PASS' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-only', action='store_true')
    parser.add_argument('--confirm-serial-slot', action='store_true')
    parser.add_argument('--timeout-seconds', type=int, default=1200)
    args = parser.parse_args()
    if not 60 <= args.timeout_seconds <= 3600:
        parser.error('timeout must be between 60 and 3600 seconds')
    if args.check_only:
        sources, tools = preflight()
        print(json.dumps({'status': 'READ_ONLY_CHECK_OK', 'sources': len(sources),
                          'testCount': len(EXPECTED_TESTS), 'tools': tools,
                          'compilerInvocations': 0, 'testInvocations': 0}))
        return 0
    if not args.confirm_serial_slot:
        parser.error('Execution requires coordinator-confirmed --confirm-serial-slot')
    return execute(args.timeout_seconds)


if __name__ == '__main__':
    raise SystemExit(main())
