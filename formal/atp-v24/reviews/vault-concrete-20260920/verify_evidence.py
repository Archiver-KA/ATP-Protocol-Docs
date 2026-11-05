"""Independent read-only verification of completed Vault43 evidence; no runner/tool execution."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile
import tomllib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
EVIDENCE = ROOT / 'formal/atp-v24/source-proof-vault-replay/runs/20260920T141826865768Z'
SUITE = 'formal/atp-v24/source-proof-vault-replay/EscrowVaultV24ConcreteReplay.t.sol:EscrowVaultV24ConcreteReplay'
BASE = 'formal/atp-v24/source-proof-vault/EscrowVaultV24SourceProof.t.sol'
WRAPPER = 'formal/atp-v24/source-proof-vault-replay/EscrowVaultV24ConcreteReplay.t.sol'
PRODUCTION = 'src/settlement/EscrowVault.sol'
BASE_PIN = '039ade305a0c7c2ca5e409fc6077853e9013105625c22ee422c33dfa945c3873'
WRAPPER_PIN = 'b482b74a106a76c2234e2efbcbd6eb69ea720fcf0f169cec4934d2b3c0626938'
RUNNER_PIN = 'dce3fc989585f28c87f418f90d4696e1a967c84eada489b177e6e23067029f06'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Duplicate JSON key: ' + str(key))
        result[key] = value
    return result


def parse(data):
    return json.loads(data, object_pairs_hook=no_duplicates)


def read(name):
    return parse((EVIDENCE / name).read_text(encoding='utf-8'))


def filesystem_manifest(directory):
    return {p.relative_to(directory).as_posix(): sha(p) for p in sorted(directory.rglob('*')) if p.is_file()}


def archive_manifest(path):
    result = {}
    with tarfile.open(path, 'r:gz') as archive:
        for member in archive:
            name = PurePosixPath(member.name)
            require(member.isfile() and not name.is_absolute() and '..' not in name.parts,
                    'Unexpected archive entry: ' + member.name)
            require(member.name not in result, 'Duplicate archive member')
            with archive.extractfile(member) as stream:
                result[member.name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return result


def read_archive_member(path, name):
    with tarfile.open(path, 'r:gz') as archive:
        with archive.extractfile(name) as stream:
            return stream.read()


def verify():
    index = read('artifact-hashes.json')
    expected_files = {p.name for p in EVIDENCE.iterdir() if p.is_file() and p.name != 'artifact-hashes.json'}
    require(set(index) == expected_files, 'Evidence hash index missing/extra top-level file')
    for name, expected in index.items():
        require(sha(EVIDENCE / name) == expected, 'Evidence hash mismatch: ' + name)
    require(index['runner.py.snapshot'] == RUNNER_PIN, 'Unexpected executed runner')

    result, raw = read('result.json'), read('stdout.json')
    require(result['status'] == 'CONCRETE_43_CASES_PASS' and result['phase'] == 'FINISHED', 'Non-pass status')
    require(result['problems'] == [] and result['processExitCode'] == 0, 'Runner problems or nonzero exit')
    require(result['symbolicVerdictUnchanged'] is True, 'Symbolic-scope marker changed')
    require(result['stdoutSha256'] == index['stdout.json'], 'Raw result digest differs')
    require(result['stderrSha256'] == index['stderr.log'] and (EVIDENCE / 'stderr.log').stat().st_size == 0,
            'Unexpected stderr binding/content')

    expected = {'test_DistributionPresence_' + format(mask, '05b') + '()' for mask in range(1, 32)}
    expected |= {'test_MaxValueSingleton_' + leg + '()' for leg in ('Buyer', 'Seller', 'Company', 'Ecosystem', 'Dispute')}
    expected |= {'test_MaxValueAllFiveLegs()'}
    expected |= {'test_MaxAggregateTwoAtoms_Order' + str(order) + '()' for order in range(6)}
    require(len(expected) == 43 and set(raw) == {SUITE}, 'Wrong raw suite')
    rows = raw[SUITE]['test_results']
    require(set(rows) == expected and len(rows) == 43, 'Wrong raw test names')
    for name, row in rows.items():
        require(row['status'] == 'Success' and row['reason'] is None and row['counterexample'] is None,
                'Non-success raw test: ' + name)
        require(set(row['kind']) == {'Unit'} and row['kind']['Unit']['gas'] > 0,
                'Missing concrete unit execution: ' + name)
    require(result['expectedSuite'] == SUITE and set(result['expectedTests']) == expected
            and len(result['expectedTests']) == 43 and result['completedTestCount'] == 43, 'Wrong result count')
    require(len(result['tests']) == 43 and {row['name'] for row in result['tests']} == expected,
            'Result row names differ')
    require({row['name']: {key: value for key, value in row.items() if key != 'name'}
             for row in result['tests']} == rows, 'Result rows disagree with raw stdout')

    manifests = {}
    for label in ('repository', 'tools', 'frozen-input'):
        before, after = read(label + '-before.json'), read(label + '-after.json')
        require(before == after, label + ' changed during run')
        manifests[label] = before
    repository, tools, frozen = (manifests[k] for k in ('repository', 'tools', 'frozen-input'))
    require(repository[BASE] == BASE_PIN and repository[WRAPPER] == WRAPPER_PIN, 'Wrong inherited predicate/wrapper')
    current_drift = [name for name, value in repository.items() if not (ROOT / name).is_file() or sha(ROOT / name) != value]
    for name, value in tools.items():
        require(sha(Path(value['path'])) == value['sha256'], 'Current tool differs from run: ' + name)
    require(frozen == filesystem_manifest(EVIDENCE / 'work/input'), 'Retained frozen files differ')
    for name, value in frozen.items():
        if name != 'foundry.toml':
            require(repository.get(name) == value, 'Frozen file differs from repository binding: ' + name)

    input_archive, work_archive = EVIDENCE / 'frozen-input.tar.gz', EVIDENCE / 'work-artifacts.tar.gz'
    for key, path in (('inputArchive', input_archive), ('workArchive', work_archive)):
        require(result[key]['file'] == path.name and result[key]['sha256'] == sha(path)
                and result[key]['bytes'] == path.stat().st_size, 'Archive summary differs')
    require(archive_manifest(input_archive) == frozen, 'Frozen archive differs from manifest')
    work_members = archive_manifest(work_archive)
    require(work_members == filesystem_manifest(EVIDENCE / 'work'), 'Work archive differs from retained work files')
    require({name.removeprefix('input/'): value for name, value in work_members.items()
             if name.startswith('input/')} == frozen, 'Work archive inputs differ')
    build_paths = [name for name in work_members if name.startswith('out/build-info/') and name.endswith('.json')]
    require(len(build_paths) == 1, 'Unexpected build-info count')
    build = parse(read_archive_member(work_archive, build_paths[0]))
    # This Foundry build-info schema records both fields as 0.8.24. The full commit is
    # checked in the archived artifact metadata and retained version-probe output below.
    require(build['solcVersion'] == '0.8.24' and build['solcLongVersion'] == '0.8.24',
            'Build-info compiler differs')
    compiler_input = build['input']
    compiled_sources = compiler_input['sources']
    normalized_sources = []
    for name, source in compiled_sources.items():
        require(set(source) == {'content'} and name in frozen, 'Unexpected compiler input: ' + name)
        original = (EVIDENCE / 'work/input' / name).read_bytes()
        content = source['content'].encode('utf-8')
        if original != content:
            require(original.replace(b'\r\n', b'\n') == content,
                    'Compiler input differs beyond CRLF-to-LF normalization: ' + name)
            normalized_sources.append(name)
    require({BASE, WRAPPER, PRODUCTION}.issubset(compiled_sources), 'Expected real sources missing from compilation')
    settings = compiler_input['settings']
    require(settings['optimizer'] == {'enabled': True, 'runs': 500} and settings['viaIR'] is True
            and settings['evmVersion'] == 'cancun', 'Unexpected effective compiler settings')
    require(settings['metadata'] == {'useLiteralContent': False, 'bytecodeHash': 'ipfs', 'appendCBOR': True},
            'Unexpected compiler metadata settings')
    diagnostics = build['output'].get('errors', [])
    require(all(row['severity'] != 'error' for row in diagnostics), 'Compiler error in build-info')

    artifact_counts = []
    selected = result['selectedCompiledArtifacts']
    require(len(selected) == 2, 'Wrong selected artifact count')
    for summary, name, source in zip(selected, ('EscrowVaultV24ConcreteReplay', 'EscrowVault'), (WRAPPER, PRODUCTION)):
        require(summary['file'] == name + '.json.gz', 'Wrong selected artifact')
        compressed = (EVIDENCE / summary['file']).read_bytes()
        raw_artifact = gzip.decompress(compressed)
        require(digest(compressed) == summary['sha256'] and digest(raw_artifact) == summary['uncompressedSha256'],
                'Artifact compressed/uncompressed hashes disagree')
        stored_path = 'out/' + source.rsplit('/', 1)[1] + '/' + name + '.json'
        require(work_members.get(stored_path) == digest(raw_artifact), 'Selected artifact differs from work archive')
        artifact = parse(raw_artifact)
        metadata = parse(artifact['rawMetadata'])
        require(metadata['compiler'] == {'version': '0.8.24+commit.e11b9ed9'}, 'Artifact compiler differs')
        require(metadata['settings']['compilationTarget'] == {source: name}, 'Artifact target differs')
        require(summary['settings'] == metadata['settings'] and summary['compiler'] == metadata['compiler'],
                'Artifact summary metadata differs')
        require(summary['compiledSourceNames'] == sorted(metadata['sources'])
                and set(metadata['sources']).issubset(compiled_sources), 'Artifact source set differs')
        built = build['output']['contracts'][source][name]
        require(parse(built['metadata']) == metadata and built['abi'] == artifact['abi'],
                'Build output ABI/metadata differs from selected artifact')
        byte_counts = {}
        for kind in ('bytecode', 'deployedBytecode'):
            actual_bytes = artifact[kind]['object'].removeprefix('0x')
            require(actual_bytes and actual_bytes == built['evm'][kind]['object'].removeprefix('0x'),
                    'Artifact bytecode differs from compiler output: ' + kind)
            byte_counts[kind] = len(bytes.fromhex(actual_bytes))
        artifact_counts.append({'contract': name, 'compilerSourceCount': len(metadata['sources']), **byte_counts})

    config = tomllib.loads((EVIDENCE / 'work/input/foundry.toml').read_text())['profile']['default']
    require(config['offline'] is True and config['ffi'] is False and config['fs_permissions'] == [],
            'Offline/FFI/filesystem configuration differs')
    require(config['test'] == 'formal/atp-v24/source-proof-vault-replay'
            and config['src'] == '_empty_src' and config['script'] == '_empty_script', 'Unexpected source/test scope')
    environment = read('environment.json')
    overrides = environment['overrides']
    require(overrides['FOUNDRY_OFFLINE'] == 'true' and overrides['FOUNDRY_FFI'] == 'false',
            'Offline/FFI environment differs')
    require(environment['rpcAndSignerEnvironmentRemoved'] is True
            and environment['osNetworkNamespace'] is False, 'Incorrect isolation scope marker')
    require(all(not any(word in name.upper() for word in ('KEY', 'RPC', 'SIGNER', 'WALLET'))
                for name in environment['retainedNames']), 'Unexpected secret/RPC variable retained')
    command = result['command']
    require(command == [tools['forge']['path'], 'test', '--root', str(EVIDENCE / 'work/input'),
                        '--offline', '--json', '--threads', '1', '--match-path', WRAPPER,
                        '--match-contract', '^EscrowVaultV24ConcreteReplay$', '--match-test', '^test_'],
            'Unexpected executed command')
    versions = read('versions.json')
    require(all(versions[name]['exitCode'] == 0 for name in ('forge', 'solc')), 'Failed version probe')
    require('0.8.24+commit.e11b9ed9.Windows.msvc' in versions['solc']['stdout'],
            'Unexpected full compiler version probe')

    return {
        'status': 'VERIFIED_CONCRETE_43_CASES_EVIDENCE',
        'resultSha256': index['result.json'], 'artifactIndexSha256': sha(EVIDENCE / 'artifact-hashes.json'),
        'runnerSnapshotSha256': RUNNER_PIN, 'exactSuiteCount': 1, 'exactSuccessfulUnitTests': 43,
        'groups': {'nonemptyPresenceMasks': 31, 'maximumSingletons': 5, 'maximumAllFive': 1, 'maximumTwoAtomOrders': 6},
        'indexedTopLevelFiles': len(index), 'repositoryBeforeAfterCount': len(repository),
        'frozenBeforeAfterCount': len(frozen), 'toolBeforeAfterCount': len(tools),
        'currentRepositoryDrift': current_drift, 'currentToolHashesMatch': True,
        'workArchiveFileCount': len(work_members), 'compilerInputSourceCount': len(compiled_sources),
        'compilerInputsMatchFrozenSourcesModuloRecordedCRLFNormalization': True,
        'compilerInputExactByteMatchCount': len(compiled_sources) - len(normalized_sources),
        'compilerInputCRLFNormalizedSources': normalized_sources, 'selectedArtifacts': artifact_counts,
        'compilerWarnings': [{'code': row.get('errorCode'), 'message': row.get('message')}
                             for row in diagnostics if row['severity'] == 'warning'],
        'baseSha256': BASE_PIN, 'wrapperSha256': WRAPPER_PIN, 'productionVaultSha256': frozen[PRODUCTION],
        'retainedFormalVerdictsChangedByReview': False,
        'limits': [
            'Fresh evidence integrity verification by the preparation author; not an external audit or an independent compiler rebuild.',
            'Finite exact-token/forwarding-actor harness cases only; no full uint256 symbolic, arbitrary-N, protocol composition or deployed-code proof.',
            'No runner, Forge, compiler, test or solver executed during this review.',
            'Recorded offline configuration is not an operating-system network isolation attestation.',
        ],
    }


def main():
    report = {'reviewedAtUtc': datetime.now(timezone.utc).isoformat(),
              'evidencePath': EVIDENCE.relative_to(ROOT).as_posix(),
              'verifierSha256': sha(Path(__file__)), 'compilerInvocations': 0,
              'testInvocations': 0, 'solverInvocations': 0, 'networkOperations': 0}
    try:
        report.update(verify())
    except Exception as error:
        report.update(status='FAILED_OR_INCOMPLETE_EVIDENCE_REVIEW', error=repr(error))
    output = HERE / 'verification.json'
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='')
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'VERIFIED_CONCRETE_43_CASES_EVIDENCE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
