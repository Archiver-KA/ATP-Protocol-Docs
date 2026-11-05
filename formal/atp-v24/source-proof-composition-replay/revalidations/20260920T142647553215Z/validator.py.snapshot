"""Serial offline 25-case replay. --validate-only never starts Forge or solc.

Execution requires --run --confirm-serial-slot after root schedules the heavy slot.
All writes remain below this companion directory. No retained Halmos verdict changes.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tarfile
import time
import traceback
import types

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = 'formal/atp-v24/source-proof-composition/DisputeCompositionV24SourceProof.t.sol'
WRAPPER = 'formal/atp-v24/source-proof-composition-replay/DisputeCompositionV24ConcreteReplay.t.sol'
CONTROL_FILES = ['run_replay.py', 'windows_job.py', 'runner-inputs.json', 'bind_preparation.py', 'README.md', 'preparation.json']


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def load_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'Duplicate JSON key: ' + key)
            result[key] = value
        return result
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique)


def repo_path(name):
    path = (ROOT / name).resolve()
    need(path.is_relative_to(ROOT), 'Repository path escapes root: ' + name)
    return path


def regular_tree(base):
    result = []
    for path in sorted(base.rglob('*')):
        need(not path.is_symlink(), 'Symlink not permitted in frozen tree: ' + str(path))
        if path.is_file():
            need(path.resolve().is_relative_to(base.resolve()), 'File escapes frozen tree')
            result.append(path)
    return result


def source_paths():
    # Include every regular file under src/lib, not just currently imported Solidity.
    return sorted(p.relative_to(ROOT).as_posix() for name in ['src', 'lib'] for p in regular_tree(ROOT / name))


def global_config_paths():
    candidates = {Path.home() / '.foundry/foundry.toml'}
    for key in ['USERPROFILE', 'HOME']:
        if os.environ.get(key):
            candidates.add(Path(os.environ[key]) / '.foundry/foundry.toml')
    return sorted(path.resolve() for path in candidates)


def record(path):
    raw = path.read_bytes()
    return {'sha256': digest(raw), 'bytes': len(raw)}


def frozen_config(candidate):
    compiler = Path(candidate['solc']['path']).as_posix()
    return f'''[profile.default]
src = "_empty_src"
test = "formal/atp-v24/source-proof-composition-replay"
script = "_empty_script"
out = "out"
cache_path = "cache"
libs = ["lib"]
solc = "{compiler}"
auto_detect_solc = false
auto_detect_remappings = false
offline = true
ffi = false
optimizer = true
optimizer_runs = 500
via_ir = true
evm_version = "cancun"
bytecode_hash = "ipfs"
cbor_metadata = true
build_info = true
chain_id = 31337
'''.encode('utf-8')


def capture_context():
    need(not (ROOT / '.env').exists(), 'Repository root .env exists; refusing to launch tools or read that file')
    global_configs = global_config_paths()
    need(not any(path.exists() for path in global_configs), 'User global Foundry configuration exists; refusing unbound overrides')
    candidate_raw = (HERE / 'runner-inputs.json').read_bytes()
    candidate = load_json(candidate_raw)
    pointer_raw = (HERE / 'preparation.json').read_bytes()
    pointer = load_json(pointer_raw)
    manifest_path = (HERE / pointer['manifest']).resolve()
    need(manifest_path.is_relative_to(HERE), 'Preparation manifest escapes companion directory')
    manifest_raw = manifest_path.read_bytes()
    need(digest(manifest_raw) == pointer['manifestSha256'], 'Preparation manifest hash mismatch')
    manifest = load_json(manifest_raw)
    need(manifest['testCount'] == candidate['testCount'] == 25, 'Expected exactly 25 cases')
    cases = manifest['cases']
    expected_tests = [x['test'] + '()' for x in cases]
    need(len(expected_tests) == len(set(expected_tests)) == 25, 'Missing or duplicate case names')
    start_sources = source_paths()
    names = set(start_sources) | {BASE, WRAPPER, 'foundry.toml', 'remappings.txt'}
    names |= {str((HERE / name).relative_to(ROOT).as_posix()) for name in CONTROL_FILES}
    names.add(manifest_path.relative_to(ROOT).as_posix())
    names |= {x['path'] for x in manifest['bindingRecords']}
    before = {name: record(repo_path(name)) for name in sorted(names)}
    raw = {name: repo_path(name).read_bytes() for name in sorted(names)}
    need(all(digest(value) == before[name]['sha256'] for name, value in raw.items()), 'Captured bytes differ from before bindings')
    need(raw[(HERE / 'runner-inputs.json').relative_to(ROOT).as_posix()] == candidate_raw,
         'Runner configuration changed during capture')
    need(raw[(HERE / 'preparation.json').relative_to(ROOT).as_posix()] == pointer_raw and
         raw[manifest_path.relative_to(ROOT).as_posix()] == manifest_raw, 'Preparation changed during capture')
    need(source_paths() == start_sources, 'Source/dependency file set changed during capture')
    for item in manifest['bindingRecords']:
        need(digest(raw[item['path']]) == item['sha256'] and len(raw[item['path']]) == item['bytes'], 'Prepared input changed: ' + item['path'])
    need(digest(raw[BASE]) == manifest['inheritedHarnessSha256'], 'Base harness pin mismatch')
    declared = re.findall(r'function\s+(test_\w+)\s*\(\s*\)', raw[WRAPPER].decode())
    need([name + '()' for name in declared] == expected_tests, 'Wrapper declarations differ from exact preparation list')
    need(candidate['suite'] == WRAPPER + ':' + candidate['contract'], 'Wrong expected suite')
    tools = {}
    for key in ['forge', 'solc']:
        item = candidate[key]
        path = Path(item['path']).resolve()
        need(path.is_file(), 'Pinned binary missing: ' + str(path))
        tools[key] = {'path': str(path), **record(path)}
        need(tools[key]['sha256'] == item['sha256'], 'Pinned tool hash mismatch: ' + key)
    return {'candidate': candidate, 'manifest': manifest, 'before': before, 'raw': raw,
            'toolsBefore': tools, 'sourcePaths': start_sources, 'expectedTests': expected_tests,
            'absentGlobalConfigs': global_configs}


def archive_bytes(destination, items):
    rows = []
    with tarfile.open(destination, 'w:gz') as archive:
        for name, raw in sorted(items.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mode, item.mtime = len(raw), 0o444, 0
            archive.addfile(item, io.BytesIO(raw))
            rows.append({'path': name, 'sha256': digest(raw), 'bytes': len(raw)})
    return {'file': destination.name, **record(destination), 'files': rows}


def stage(context, evidence):
    workspace = evidence / 'workspace'
    workspace.mkdir()
    selected = {name: raw for name, raw in context['raw'].items() if name.startswith(('src/', 'lib/')) or name in [BASE, WRAPPER, 'remappings.txt']}
    selected['foundry.toml'] = frozen_config(context['candidate'])
    # dotenv searches upward: an intentionally empty local file prevents ancestor loading.
    selected['.env'] = b''
    for name, raw in selected.items():
        path = workspace / name
        need(path.resolve().is_relative_to(workspace.resolve()), 'Unsafe staged path')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    for name in ['_empty_src', '_empty_script', 'out', 'cache', 'tmp', 'user-home', 'user-home/AppData', 'user-home/LocalAppData']:
        (workspace / name).mkdir(exist_ok=True)
    need((workspace / '.env').read_bytes() == b'', 'Staged dotenv guard is not empty')
    context['stagedInputs'] = {name: {'sha256': digest(raw), 'bytes': len(raw)} for name, raw in selected.items()}
    context['workspace'] = workspace
    context['inputArchive'] = archive_bytes(evidence / 'frozen-build-inputs.tar.gz', selected)
    source_records = {name: raw for name, raw in context['raw'].items() if not name.startswith(('src/', 'lib/'))}
    context['controlArchive'] = archive_bytes(evidence / 'frozen-review-controls.tar.gz', source_records)
    write_json(evidence / 'staged-inputs.json', context['stagedInputs'])


def environment(context):
    workspace = context['workspace']
    env = {key: value for key, value in os.environ.items() if key.upper() in ['SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATHEXT', 'PROCESSOR_ARCHITECTURE', 'NUMBER_OF_PROCESSORS']}
    system_root = os.environ.get('SYSTEMROOT', 'C:/Windows')
    env.update(PATH=str(Path(system_root) / 'System32'), TEMP=str(workspace / 'tmp'), TMP=str(workspace / 'tmp'),
               USERPROFILE=str(workspace / 'user-home'),
               APPDATA=str(workspace / 'user-home/AppData'), LOCALAPPDATA=str(workspace / 'user-home/LocalAppData'),
               FOUNDRY_PROFILE='default', FOUNDRY_CONFIG=str(workspace / 'foundry.toml'),
               FOUNDRY_SOLC=context['toolsBefore']['solc']['path'], FOUNDRY_OFFLINE='true', FOUNDRY_FFI='false',
               FOUNDRY_OUT=str(workspace / 'out'), FOUNDRY_CACHE_PATH=str(workspace / 'cache'),
               FOUNDRY_THREADS='1', RAYON_NUM_THREADS='1', DO_NOT_TRACK='1', NO_COLOR='1')
    return env


def execute(context, evidence, mode, timeout):
    # Execute captured helper bytes directly, never a potentially stale imported .pyc.
    helper_name = (HERE / 'windows_job.py').relative_to(ROOT).as_posix()
    helper = types.ModuleType('bound_windows_job')
    exec(compile(context['raw'][helper_name], helper_name, 'exec'), helper.__dict__)
    run_owned = helper.run_owned
    env = environment(context)
    executions = []
    for name in ['forge', 'solc']:
        info = run_owned([context['toolsBefore'][name]['path'], '--version'], cwd=context['workspace'], env=env,
                         stdout_path=evidence / (name + '-version.stdout'), stderr_path=evidence / (name + '-version.stderr'), timeout_seconds=30)
        executions.append(info)
        version = (evidence / (name + '-version.stdout')).read_text(encoding='utf-8', errors='replace')
        need(info['exitCode'] == 0 and not info['timedOut'], name + ' version invocation failed')
        need(all(token in version for token in context['candidate'][name]['versionTokens']), name + ' version differs from pin')
    write_json(evidence / 'version-executions.json', executions)
    if mode == 'preflight':
        return None
    tests = context['expectedTests']
    # Match the exact method whether a Foundry filter uses a name or a signature.
    # The result validator independently requires the 25 exact full signatures.
    regex = '^(' + '|'.join(re.escape(name[:-2]) for name in tests) + r')(\(\))?$'
    command = [context['toolsBefore']['forge']['path'], 'test', '--root', str(context['workspace']),
               '--config-path', str(context['workspace'] / 'foundry.toml'), '--offline', '--threads', '1',
               '--json', '--match-contract', '^' + context['candidate']['contract'] + '$', '--match-test', regex]
    write_json(evidence / 'command.json', {'command': command, 'environment': env, 'cwd': str(context['workspace']),
                                         'timeoutSeconds': timeout, 'serialSlotIsCallerAssertion': True})
    def started(info):
        write_json(evidence / 'execution-started.json', {'startedAtUtc': stamp(), **info})
        print(json.dumps({'state': 'RUNNING_OWNED_JOB', 'pid': info['pid'], 'evidence': str(evidence)}), flush=True)
    result = run_owned(command, cwd=context['workspace'], env=env, stdout_path=evidence / 'stdout.json',
                       stderr_path=evidence / 'stderr.log', timeout_seconds=timeout, on_start=started)
    write_json(evidence / 'execution.json', result)
    return result


def validate_tests(context, evidence, execution):
    need(execution['exitCode'] == 0 and not execution['timedOut'], 'Forge did not finish successfully: ' + str(execution))
    suites = load_json((evidence / 'stdout.json').read_bytes())
    expected_suite = context['candidate']['suite']
    need(isinstance(suites, dict) and set(suites) == {expected_suite}, 'Unexpected/missing suite; expected exactly ' + expected_suite)
    tests = suites[expected_suite].get('test_results')
    need(isinstance(tests, dict) and set(tests) == set(context['expectedTests']) and len(tests) == 25, 'Missing, extra or duplicate concrete test signatures')
    failures = {name: row for name, row in tests.items() if row.get('status') != 'Success'}
    need(not failures, 'Concrete test failure/skip: ' + ', '.join(failures))
    return [{'name': name, **tests[name]} for name in context['expectedTests']]


def check_settings(settings, candidate, metadata=False):
    wanted = candidate['compilerSettings']
    for key in ['optimizer', 'viaIR', 'evmVersion', 'libraries']:
        need(settings.get(key) == wanted[key], 'Compiler setting mismatch: ' + key)
    need(settings.get('metadata', {}).get('bytecodeHash') == 'ipfs', 'Compiler metadata hash policy mismatch')
    # Raw metadata omits appendCBOR=true; actual build-info input must state it explicitly.
    if not metadata:
        need(settings.get('metadata', {}).get('appendCBOR') is True, 'Compiler input did not enable CBOR')


def classify_source_only_alias(artifact, relative_path, build_outputs):
    """Accept only a compiler-bound named-import alias with no contract of its own."""
    need(set(artifact) == {'abi', 'bytecode', 'deployedBytecode', 'ast', 'id'},
         'Missing metadata is not a recognized source-only artifact schema')
    need(artifact['abi'] == [] and
         artifact['bytecode'] == artifact['deployedBytecode'] == {'object': '0x', 'linkReferences': {}},
         'Source-only alias must have empty ABI, bytecodes and link references')
    ast = artifact['ast']
    need(isinstance(ast, dict) and ast.get('nodeType') == 'SourceUnit', 'Alias lacks a SourceUnit AST')
    source = ast.get('absolutePath')
    name = Path(relative_path).stem
    need(isinstance(source, str) and Path(relative_path).parent.name == Path(source).name,
         'Alias artifact path disagrees with source AST')
    matches = [output for output in build_outputs
               if output.get('sources', {}).get(source) == {'id': artifact['id'], 'ast': ast}]
    need(len(matches) == 1, 'Alias source id/AST must match exactly one frozen compiler output')
    output = matches[0]
    need(not output['contracts'].get(source), 'A compiled contract source cannot bypass metadata validation')
    nodes = ast.get('nodes')
    need(isinstance(nodes, list) and all(node.get('nodeType') in {'PragmaDirective', 'ImportDirective'} for node in nodes),
         'Alias source contains a declaration other than pragma/import')
    imports = [node for node in nodes if node['nodeType'] == 'ImportDirective']
    need(len(imports) == 1, 'Only a singular named-import source alias is supported')
    imported = imports[0]
    aliases = imported.get('symbolAliases')
    need(imported.get('scope') == ast.get('id') and imported.get('unitAlias') == '' and
         isinstance(aliases, list) and len(aliases) == 1, 'Malformed named-import alias')
    alias = aliases[0]
    foreign = alias.get('foreign', {})
    declaration = foreign.get('referencedDeclaration')
    need(alias.get('local') == name and foreign.get('nodeType') == 'Identifier' and type(declaration) is int and
         ast.get('exportedSymbols') == {name: [declaration]}, 'Alias/exported-symbol reference mismatch')
    imported_source = imported.get('absolutePath')
    imported_ast = output['sources'].get(imported_source, {}).get('ast', {})
    need(imported_ast.get('nodeType') == 'SourceUnit' and imported.get('sourceUnit') == imported_ast.get('id') and
         imported_ast.get('absolutePath') == imported_source, 'Imported source-unit reference mismatch')
    foreign_name = foreign.get('name')
    definitions = [node for node in imported_ast.get('nodes', [])
                   if node.get('id') == declaration and node.get('nodeType') == 'ContractDefinition' and node.get('name') == foreign_name]
    need(len(definitions) == 1 and imported_ast.get('exportedSymbols', {}).get(foreign_name) == [declaration] and
         foreign_name in output['contracts'].get(imported_source, {}), 'Alias does not resolve to a compiled exported contract/library')
    return {'classification': 'SOURCE_ONLY_NAMED_IMPORT_ALIAS', 'source': source, 'sourceId': artifact['id'],
            'alias': name, 'importedSource': imported_source, 'importedName': foreign_name,
            'referencedDeclaration': declaration, 'notACompiledContract': True}


def validate_artifacts(context):
    out = context['workspace'] / 'out'
    build_infos = sorted((out / 'build-info').glob('*.json'))
    need(build_infos, 'No retained full build-info was emitted')
    build_rows, compiled_sources, contract_keys, build_outputs = [], set(), set(), []
    for path in build_infos:
        build = load_json(path.read_bytes())
        need(build.get('solcVersion') == '0.8.24', 'Build-info compiler version mismatch')
        compiler_input = build['input']
        need(compiler_input['language'] == 'Solidity', 'Unexpected compilation language')
        check_settings(compiler_input['settings'], context['candidate'])
        source_rows = []
        for name, entry in compiler_input['sources'].items():
            need(set(entry) == {'content'} and name in context['stagedInputs'], 'Unbound source/import callback input: ' + name)
            raw = (context['workspace'] / name).read_bytes()
            embedded = entry['content'].encode('utf-8')
            need(embedded in [raw, raw.replace(b'\r\n', b'\n')], 'Compiler source content differs from frozen bytes: ' + name)
            source_rows.append({'path': name, 'compilerContentSha256': digest(embedded),
                                'sourceRepresentation': 'RAW' if embedded == raw else 'FOUNDRY_LF_REPRESENTATION'})
            compiled_sources.add(name)
        for source, group in build['output']['contracts'].items():
            for name in group:
                contract_keys.add(source + ':' + name)
        build_outputs.append(build['output'])
        build_rows.append({'path': path.relative_to(out).as_posix(), **record(path), 'settings': compiler_input['settings'], 'sources': source_rows})
    need(BASE in compiled_sources and WRAPPER in compiled_sources, 'Base or companion not compiled')
    need(context['candidate']['suite'] in contract_keys, 'Companion missing from compiler output')
    artifact_rows, targets, aliases, alias_keys = [], set(), [], set()
    for path in regular_tree(out):
        if path.suffix != '.json' or 'build-info' in path.relative_to(out).parts:
            continue
        artifact = load_json(path.read_bytes())
        if 'rawMetadata' not in artifact:
            alias = classify_source_only_alias(artifact, path.relative_to(out).as_posix(), build_outputs)
            key = (alias['source'], alias['alias'])
            need(key not in alias_keys, 'Duplicate source-only alias artifact')
            alias_keys.add(key)
            aliases.append({'path': path.relative_to(out).as_posix(), **record(path), **alias})
            continue
        need(isinstance(artifact.get('abi'), list) and isinstance(artifact.get('rawMetadata'), str), 'Unexpected contract artifact schema: ' + str(path))
        metadata = load_json(artifact['rawMetadata'].encode())
        need(metadata['compiler']['version'] == context['candidate']['compilerVersion'], 'Artifact compiler version mismatch')
        check_settings(metadata['settings'], context['candidate'], metadata=True)
        target = metadata['settings']['compilationTarget']
        need(len(target) == 1, 'Artifact target is not singular')
        source, name = next(iter(target.items()))
        key = source + ':' + name
        need(key in contract_keys and key not in targets, 'Unexpected or duplicate compiled artifact target: ' + key)
        targets.add(key)
        artifact_rows.append({'path': path.relative_to(out).as_posix(), 'target': key, **record(path), 'compiler': metadata['compiler'], 'settings': metadata['settings']})
    need(targets == contract_keys, 'Not every compiled contract output has exactly one archived artifact')
    return {'buildInfos': build_rows, 'artifacts': artifact_rows, 'sourceOnlyAliasArtifacts': aliases,
            'compiledSourceCount': len(compiled_sources), 'contractArtifactCount': len(artifact_rows),
            'sourceOnlyAliasArtifactCount': len(aliases)}


def final_bindings(context):
    after = {name: record(repo_path(name)) if repo_path(name).is_file() else {'missing': True} for name in context['before']}
    tools_after = {name: {'path': item['path'], **record(Path(item['path']))} for name, item in context['toolsBefore'].items()}
    changed = [name for name in context['before'] if context['before'][name] != after[name]]
    if source_paths() != context['sourcePaths']:
        changed.append('SRC_LIB_FILE_PATH_SET')
    if (ROOT / '.env').exists():
        changed.append('ROOT_DOTENV_APPEARED')
    if global_config_paths() != context['absentGlobalConfigs'] or any(path.exists() for path in context['absentGlobalConfigs']):
        changed.append('USER_GLOBAL_FOUNDRY_CONFIG_CHANGED')
    if 'workspace' in context:
        for name, before in context['stagedInputs'].items():
            path = context['workspace'] / name
            if not path.is_file() or record(path) != before:
                changed.append('STAGED:' + name)
        actual_source = sorted(p.relative_to(context['workspace']).as_posix() for name in ['src', 'lib'] for p in regular_tree(context['workspace'] / name))
        expected_source = sorted(name for name in context['stagedInputs'] if name.startswith(('src/', 'lib/')))
        if actual_source != expected_source:
            changed.append('STAGED_SRC_LIB_PATH_SET')
        if not (context['workspace'] / '.env').is_file() or (context['workspace'] / '.env').read_bytes() != b'':
            changed.append('STAGED_DOTENV_GUARD_CHANGED')
    return after, tools_after, changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--validate-only', action='store_true')
    mode.add_argument('--preflight', action='store_true', help='Pinned binary --version only; no compiler/test invocation')
    mode.add_argument('--run', action='store_true')
    parser.add_argument('--confirm-serial-slot', action='store_true')
    parser.add_argument('--timeout-seconds', type=int, default=3600)
    args = parser.parse_args()
    if args.run and not args.confirm_serial_slot:
        parser.error('--run requires an explicitly scheduled --confirm-serial-slot')
    if not 60 <= args.timeout_seconds <= 7200:
        parser.error('Timeout must be between 60 and 7200 seconds')
    evidence = HERE / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    evidence.mkdir(parents=True, exist_ok=False)
    report = {'schema': 'atp-v24-concrete-composition-execution-v1', 'status': 'INCOMPLETE_RUN_NOT_ACCEPTED',
              'startedAtUtc': stamp(), 'mode': 'compile-and-test' if args.run else 'preflight' if args.preflight else 'validate-only',
              'reason': 'Execution has not recorded completion; no success may be inferred from this record.',
              'changesHalmosDisposition': False, 'problems': [], 'limitations': [
                  '25 concrete finite cases only; arbitrary fee-claim caller remains symbolic-only scope.',
                  'Native offline Forge with cleared environment and explicit local config; not an OS network namespace.',
                  'No RPC/fork/broadcast/signing arguments are supplied and FFI is disabled.',
                  'The serial flag is caller scheduling confirmation, not global process detection.',
                  'Compiler templates and tests do not establish deployed behavior or whole-protocol safety.']}
    write_json(evidence / 'result.json', report)
    context, lock_fd = None, None
    lock_path = HERE / 'runner-active.lock'
    lock_raw = json.dumps({'pid': os.getpid(), 'evidence': str(evidence), 'startedAtUtc': report['startedAtUtc']}).encode()
    try:
        if args.run or args.preflight:
            lock_fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(lock_fd, lock_raw)
        context = capture_context()
        need(args.timeout_seconds <= context['candidate']['maximumWallSeconds'], 'Timeout exceeds pinned maximum')
        write_json(evidence / 'repo-before.json', context['before'])
        write_json(evidence / 'tools-before.json', context['toolsBefore'])
        (evidence / 'runner.py.snapshot').write_bytes(context['raw'][Path(__file__).relative_to(ROOT).as_posix()])
        (evidence / 'windows_job.py.snapshot').write_bytes(context['raw'][(HERE / 'windows_job.py').relative_to(ROOT).as_posix()])
        stage(context, evidence)
        report['inputArchive'], report['controlArchive'] = context['inputArchive'], context['controlArchive']
        report['expectedSuite'], report['expectedTests'] = context['candidate']['suite'], context['expectedTests']
        if args.validate_only:
            report['status'] = 'INPUTS_VALIDATED_NO_TOOL_EXECUTION'
        else:
            execution = execute(context, evidence, 'preflight' if args.preflight else 'run', args.timeout_seconds)
            if args.preflight:
                report['status'] = 'PREFLIGHT_PASS_NO_COMPILATION_OR_TESTS'
            else:
                report['execution'] = execution
                report['tests'] = validate_tests(context, evidence, execution)
                report['compilerValidation'] = validate_artifacts(context)
                report['status'] = 'CONCRETE_25_CASES_PASS'
        report.pop('reason', None)
    except (Exception, KeyboardInterrupt) as error:
        report['status'] = 'INCOMPLETE_OR_FAILED'
        report['problems'].append(repr(error))
        (evidence / 'controller-error.txt').write_text(traceback.format_exc(), encoding='utf-8')
    finally:
        if context is not None:
            try:
                after, tools_after, changes = final_bindings(context)
                write_json(evidence / 'repo-after.json', after)
                write_json(evidence / 'tools-after.json', tools_after)
                report['changedInputs'] = changes
                report['toolsUnchanged'] = tools_after == context['toolsBefore']
                if changes or not report['toolsUnchanged']:
                    report['status'] = 'INCOMPLETE_OR_FAILED'
                    report['problems'].append('Source, settings, staged input or tool binding changed')
            except Exception as error:
                report['status'] = 'INCOMPLETE_OR_FAILED'
                report['problems'].append('After-binding failure: ' + repr(error))
            if 'workspace' in context:
                try:
                    outputs = {str(path.relative_to(context['workspace']).as_posix()): path.read_bytes()
                               for name in ['out', 'cache'] for path in regular_tree(context['workspace'] / name)}
                    report['compiledArtifactsArchive'] = archive_bytes(evidence / 'all-compiled-artifacts.tar.gz', outputs)
                except Exception as error:
                    report['status'] = 'INCOMPLETE_OR_FAILED'
                    report['problems'].append('Artifact archive failure: ' + repr(error))
        if lock_fd is not None:
            os.close(lock_fd)
            try:
                need(lock_path.read_bytes() == lock_raw, 'Owned lock content changed; it is retained for review')
                lock_path.unlink()
            except Exception as error:
                report['status'] = 'INCOMPLETE_OR_FAILED'
                report['problems'].append('Owned lock cleanup failure: ' + repr(error))
        report['finishedAtUtc'] = stamp()
        report['evidenceFiles'] = {path.name: record(path) for path in sorted(evidence.iterdir()) if path.is_file() and path.name != 'result.json'}
        write_json(evidence / 'result.json', report)
    print(json.dumps({'status': report['status'], 'result': str(evidence / 'result.json'), 'problems': report['problems']}, indent=2), flush=True)
    return 1 if report['status'] == 'INCOMPLETE_OR_FAILED' else 0


if __name__ == '__main__':
    raise SystemExit(main())
