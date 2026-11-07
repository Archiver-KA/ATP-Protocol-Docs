"""Read-only verification of support20 evidence; reuses hash/archive primitives, not runner code."""
from datetime import datetime, timezone
import gzip
import importlib.util
import json
from pathlib import Path
import re
import tomllib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HELPER = HERE.parent / 'vault-concrete-20260920/verify_evidence.py'
spec = importlib.util.spec_from_file_location('vault_evidence_primitives', HELPER)
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
EVIDENCE = ROOT / 'deployments/bsc-testnet-v24/support/runs/20260920T142710045882Z'
h.EVIDENCE = EVIDENCE
require, sha, parse, read = h.require, h.sha, h.parse, h.read
PINS = {
    'BscTestnetAuthorityWallet.sol': '39bb1e7dc3955ed9d842ab00c53e5287547f7f3b61e5695b59f1bf13aa19fe8b',
    'BscTestnetAuthorityWallet.t.sol': '8ce2e0eb80dfd48163b57536fff2ba5d6b0b150448fb36bd21f1cfeb6ad87fbd',
    'DeployBscTestnetAuthorityWallets.s.sol': '2f80d5619b5ca080d52a7abe04d62e789d156ad61f84900184dc75ca1e4a4ef7',
    'DeployBscTestnetAuthorityWallets.t.sol': 'f73f37adceeedb5e35ce72af70f9db57f6e62089b1843605cb526adb950ed0e8',
}
SUITES = {
    'support/BscTestnetAuthorityWallet.t.sol:BscTestnetAuthorityWalletTest': 12,
    'support/DeployBscTestnetAuthorityWallets.t.sol:DeployBscTestnetAuthorityWalletsTest': 8,
}
RUNNER_PIN = 'f59dd5694158e65a1f9ba67a0f33a4a7913e9d91aaaa0ac6bd5ef5d39487ff56'


def verify():
    index, result, raw = read('artifact-hashes.json'), read('result.json'), read('stdout.json')
    require(set(index) == {p.name for p in EVIDENCE.iterdir() if p.is_file() and p.name != 'artifact-hashes.json'},
            'Missing/extra indexed file')
    for name, value in index.items():
        require(sha(EVIDENCE / name) == value, 'Index mismatch: ' + name)
    require(index['runner.py.snapshot'] == RUNNER_PIN, 'Wrong executed runner')
    require(result['status'] == 'CONCRETE_20_TESTS_PASS' and result['phase'] == 'FINISHED'
            and result['includeDeploymentScript'] is True, 'Wrong run status/mode')
    require(result['processExitCode'] == 0 and result['problems'] == []
            and result['expectedTestCount'] == result['completedTestCount'] == 20, 'Wrong completion/count')
    require(result['scriptRunEntryPointInvoked'] is False, 'Script-run claim differs')
    require(set(raw) == set(SUITES) == set(result['expectedSuites']), 'Wrong suite keys')
    normalized_result = {}
    for row in result['tests']:
        key = (row['suite'], row['name'])
        require(key not in normalized_result, 'Duplicate summarized test')
        normalized_result[key] = {k: v for k, v in row.items() if k not in ('suite', 'name')}
    observed = {}
    for suite, count in SUITES.items():
        relative = suite.split(':', 1)[0]
        source = EVIDENCE / 'work/input' / relative
        require(sha(source) == PINS[source.name], 'Wrong selected test source')
        expected = {name + '()' for name in re.findall(r'function\s+(test_\w+)\(\)', source.read_text())}
        require(len(expected) == count and set(raw[suite]['test_results']) == expected
                and len(result['expectedSuites'][suite]) == count
                and set(result['expectedSuites'][suite]) == expected, 'Wrong per-suite test names/count')
        for name, row in raw[suite]['test_results'].items():
            require(row['status'] == 'Success' and row['reason'] is None and row['counterexample'] is None
                    and set(row['kind']) == {'Unit'} and row['kind']['Unit']['gas'] > 0, 'Non-success concrete test')
            observed[(suite, name)] = row
    require(observed == normalized_result and len(observed) == 20, 'Raw/summarized results differ')

    manifests = {}
    for name in ('repository', 'tools', 'frozen-input'):
        before, after = read(name + '-before.json'), read(name + '-after.json')
        require(before == after, name + ' changed during run')
        manifests[name] = before
    repository, tools, frozen = (manifests[name] for name in ('repository', 'tools', 'frozen-input'))
    drift = [name for name, value in repository.items() if not (ROOT / name).is_file() or sha(ROOT / name) != value]
    for filename, value in PINS.items():
        require(frozen['support/' + filename] == value
                and repository['deployments/bsc-testnet-v24/support/' + filename] == value, 'Source pin mismatch')
    require(result['selectedSourcePins'] == PINS, 'Wrong result source pins')
    for name, value in frozen.items():
        original = 'deployments/bsc-testnet-v24/' + name if name.startswith('support/') else name
        if name != 'foundry.toml':
            require(repository.get(original) == value, 'Frozen/repository mismatch: ' + name)
    require(frozen == h.filesystem_manifest(EVIDENCE / 'work/input'), 'Frozen retained files changed')
    for name, value in tools.items():
        require(sha(Path(value['path'])) == value['sha256'], 'Current tool changed: ' + name)
    for key, filename in (('inputArchive', 'frozen-input.tar.gz'), ('workArchive', 'work-artifacts.tar.gz')):
        require(result[key]['file'] == filename and result[key]['sha256'] == sha(EVIDENCE / filename)
                and result[key]['bytes'] == (EVIDENCE / filename).stat().st_size, 'Archive summary mismatch')
    require(h.archive_manifest(EVIDENCE / 'frozen-input.tar.gz') == frozen, 'Input archive mismatch')
    archive_path = EVIDENCE / 'work-artifacts.tar.gz'
    work = h.archive_manifest(archive_path)
    require(work == h.filesystem_manifest(EVIDENCE / 'work'), 'Work archive mismatch')
    builds = [name for name in work if name.startswith('out/build-info/') and name.endswith('.json')]
    require(len(builds) == 1, 'Unexpected build count')
    build = parse(h.read_archive_member(archive_path, builds[0]))
    require(build['solcVersion'] == build['solcLongVersion'] == '0.8.24', 'Wrong build compiler')
    sources, settings = build['input']['sources'], build['input']['settings']
    normalized = []
    for name, entry in sources.items():
        require(set(entry) == {'content'} and name in frozen, 'Unexpected compiler input source')
        original = (EVIDENCE / 'work/input' / name).read_bytes()
        compiled = entry['content'].encode()
        if original != compiled:
            require(original.replace(b'\r\n', b'\n') == compiled, 'Source change beyond CRLF normalization')
            normalized.append(name)
    require(settings['optimizer'] == {'enabled': True, 'runs': 500} and settings['viaIR'] is True
            and settings['evmVersion'] == 'cancun'
            and settings['metadata'] == {'useLiteralContent': False, 'bytecodeHash': 'ipfs', 'appendCBOR': True},
            'Wrong effective compiler settings')
    require(all(row['severity'] != 'error' for row in build['output'].get('errors', [])), 'Compiler error')
    targets = [('BscTestnetAuthorityWallet', 'BscTestnetAuthorityWallet.sol'),
               ('BscTestnetAuthorityWalletTest', 'BscTestnetAuthorityWallet.t.sol'),
               ('DeployBscTestnetAuthorityWallets', 'DeployBscTestnetAuthorityWallets.s.sol'),
               ('DeployBscTestnetAuthorityWalletsTest', 'DeployBscTestnetAuthorityWallets.t.sol')]
    artifacts = []
    require(len(result['selectedCompiledArtifacts']) == 4, 'Wrong artifact count')
    for summary, (name, filename) in zip(result['selectedCompiledArtifacts'], targets):
        require(summary['file'] == name + '.json.gz', 'Wrong artifact name')
        compressed = (EVIDENCE / summary['file']).read_bytes()
        data = gzip.decompress(compressed)
        require(h.digest(compressed) == summary['sha256'] and h.digest(data) == summary['uncompressedSha256'],
                'Artifact digest mismatch')
        require(work['out/' + filename + '/' + name + '.json'] == h.digest(data), 'Artifact/archive mismatch')
        artifact = parse(data)
        metadata = parse(artifact['rawMetadata'])
        require(metadata['compiler'] == {'version': '0.8.24+commit.e11b9ed9'}
                and metadata['settings']['compilationTarget'] == {'support/' + filename: name},
                'Artifact compiler/target mismatch')
        require(summary['compiler'] == metadata['compiler'] and summary['settings'] == metadata['settings']
                and summary['compiledSourceNames'] == sorted(metadata['sources']), 'Artifact summary mismatch')
        require(set(metadata['sources']).issubset(sources), 'Unbound artifact input')
        built = build['output']['contracts']['support/' + filename][name]
        require(parse(built['metadata']) == metadata and built['abi'] == artifact['abi'], 'Compiler ABI/metadata mismatch')
        lengths = {}
        for kind in ('bytecode', 'deployedBytecode'):
            code = artifact[kind]['object'].removeprefix('0x')
            require(code and code == built['evm'][kind]['object'].removeprefix('0x'), 'Compiled bytecode mismatch')
            lengths[kind] = len(bytes.fromhex(code))
        artifacts.append({'contract': name, **lengths})
    config = tomllib.loads((EVIDENCE / 'work/input/foundry.toml').read_text())['profile']['default']
    require(config['ffi'] is False and config['offline'] is True and config['fs_permissions'] == [],
            'Config isolation mismatch')
    require(config['src'] == '_empty_src' and config['script'] == '_empty_script' and config['test'] == 'support',
            'Config scope mismatch')
    environment = read('environment.json')
    require(environment['overrides']['FOUNDRY_OFFLINE'] == 'true'
            and environment['overrides']['FOUNDRY_FFI'] == 'false'
            and environment['rpcAndSignerEnvironmentRemoved'] is True, 'Environment mismatch')
    require(result['command'] == [tools['forge']['path'], 'test', '--root', str(EVIDENCE / 'work/input'),
                                 '--offline', '--json', '--threads', '1', '--match-path', 'support/*.t.sol',
                                 '--match-contract', '^(BscTestnetAuthorityWalletTest|DeployBscTestnetAuthorityWalletsTest)$',
                                 '--match-test', '^test_'], 'Command mismatch')
    require(result['stdoutSha256'] == index['stdout.json'] and result['stderrSha256'] == index['stderr.log']
            and (EVIDENCE / 'stderr.log').stat().st_size == 0, 'Output binding mismatch')
    versions = read('versions.json')
    require(all(versions[name]['exitCode'] == 0 for name in ('forge', 'solc'))
            and '0.8.24+commit.e11b9ed9.Windows.msvc' in versions['solc']['stdout'], 'Version probes mismatch')
    return {'status': 'VERIFIED_CONCRETE_20_TESTS_EVIDENCE', 'resultSha256': index['result.json'],
            'artifactIndexSha256': sha(EVIDENCE / 'artifact-hashes.json'),
            'exactSuiteCounts': SUITES, 'exactSuccessCount': 20, 'selectedArtifacts': artifacts,
            'indexedFiles': len(index), 'repositoryBindingCount': len(repository), 'frozenInputCount': len(frozen),
            'toolCount': len(tools), 'workArchiveFileCount': len(work), 'compilerSourceCount': len(sources),
            'compilerInputExactMatchCount': len(sources) - len(normalized),
            'compilerInputCRLFNormalizedSources': normalized, 'currentRepositoryDrift': drift,
            'sourcePins': PINS, 'compilerInvocations': 0, 'testInvocations': 0, 'networkOperations': 0,
            'limitations': ['Internal evidence review by preparation author, not an external audit or compiler rebuild.',
                            'Concrete local tests only; script.run(), real signing, RPC simulation, broadcast and deployed runtime linkage remain unverified.']}


report = {'reviewedAtUtc': datetime.now(timezone.utc).isoformat(),
          'evidencePath': EVIDENCE.relative_to(ROOT).as_posix(),
          'verifierSha256': sha(Path(__file__)), 'helperSha256': sha(HELPER)}
try:
    report.update(verify())
except Exception as error:
    report.update(status='FAILED_OR_INCOMPLETE_EVIDENCE_REVIEW', error=repr(error))
(HERE / 'verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='')
print(json.dumps(report, indent=2))
raise SystemExit(0 if report['status'] == 'VERIFIED_CONCRETE_20_TESTS_EVIDENCE' else 1)
