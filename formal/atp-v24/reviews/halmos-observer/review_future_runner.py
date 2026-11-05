"""Bounded synthetic checks of selected pure runner helpers; no toolchain execution."""
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TOOLCHAIN = ROOT / 'formal/atp-v24/toolchain/halmos'
MAIN = ROOT / '.audit-tools/halmos-v24-cache/archive-v0/TtGFl8wvihLPVdNm/halmos/__main__.py'
EXPECTED = {
    'source-proof-runner.py': '97a7d60434607a0dfcfe386d8487a9a2a8fa399adb40fbf12cc069ed4faf9de9',
    'source-proof-worker.py': 'c08cc5a4614e37156bf3e641250e6b4307df34d5f63bf6bfb2fc6eeb5711ea2c',
    'source-proof-observer.py': '3b8811d4603958c30ae39ab1faf0a935742b361aff1f8b98df13b96408a92a9b',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    captured = {str((TOOLCHAIN / name).relative_to(ROOT)): (TOOLCHAIN / name).read_bytes() for name in EXPECTED}
    captured[str(MAIN.relative_to(ROOT))] = MAIN.read_bytes()
    rows = []
    def check(name, value):
        rows.append({'check': name, 'pass': bool(value)})
    def functions(path, names, namespace):
        tree = ast.parse(captured[str(path.relative_to(ROOT))].decode())
        nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
        if {node.name for node in nodes} != set(names):
            raise ValueError('Required helper not present')
        module = ast.Module(body=nodes, type_ignores=[])
        exec(compile(module, str(path), 'exec'), namespace)
        return namespace
    for name, expected in EXPECTED.items():
        check('reviewed source pin ' + name, sha(captured[str((TOOLCHAIN / name).relative_to(ROOT))]) == expected)
    check('pinned Halmos result/filter source', sha(captured[str(MAIN.relative_to(ROOT))]) == '49adc2f633fd56d3900c8990bdd99de26e25314716f31c1e9f7d4b16d9296876')
    select = functions(TOOLCHAIN / 'source-proof-runner.py', ['select_checks'], {'re': re})['select_checks']
    test_regex = functions(MAIN, ['test_regex'], {})['test_regex']
    lanes = {
        'award': ('source-proof-award/ArbitrationAwardAuthoritySourceProof.t.sol', 13),
        'vault': ('source-proof-vault/EscrowVaultV24SourceProof.t.sol', 12),
        'composition': ('source-proof-composition/DisputeCompositionV24SourceProof.t.sol', 6),
    }
    selections = []
    for lane, (name, count) in lanes.items():
        path = ROOT / 'formal/atp-v24' / name
        raw = path.read_bytes()
        captured[str(path.relative_to(ROOT))] = raw
        declared, selected, pattern = select(raw, lane, None)
        exact, subset, subset_pattern = select(raw, lane, [declared[-1]])
        selected_pattern = test_regex(SimpleNamespace(match_test=subset_pattern, function='check_'))
        actual = [candidate for candidate in declared if re.search(selected_pattern, candidate + '(uint256)')]
        check(lane + ' exact subset and pinned Halmos filter',
              len(declared) == count and selected == declared and exact == declared and subset == actual == [declared[-1]] and
              not re.search(selected_pattern, 'prefix_' + declared[-1] + '(uint256)') and
              not re.search(selected_pattern, declared[-1] + 'Suffix(uint256)'))
        for label, requested in [('unknown', ['check_NotDeclared']), ('duplicate', [declared[0], declared[0]])]:
            rejected = False
            try:
                select(raw, lane, requested)
            except RuntimeError:
                rejected = True
            check(lane + ' rejects ' + label + ' selection', rejected)
        selections.append({'lane': lane, 'declaredCount': len(declared), 'fullPattern': pattern, 'subsetPattern': subset_pattern})
    folder = HERE / 'future-runner-controls' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    prefix = folder / 'empty-prefix'
    prefix.mkdir()
    fake_os = SimpleNamespace(environ={'PYTHONPYCACHEPREFIX': str(prefix), 'PYTHONUNBUFFERED': '1'})
    fake_sys = SimpleNamespace(pycache_prefix=str(prefix), dont_write_bytecode=True, flags=SimpleNamespace(no_user_site=1))
    helpers = functions(TOOLCHAIN / 'source-proof-worker.py', ['empty_cache_prefix', 'active_python_cache', 'namespace_command'],
                        {'Path': Path, 'os': fake_os, 'sys': fake_sys, 'HERE': TOOLCHAIN,
                         'VENV': Path('/selected/venv'), 'TOOLS': Path('/selected/tools')})
    check('empty prefix plus launch guards accepted', helpers['active_python_cache']()['empty'] is True)
    (prefix / 'cached.pyc').write_bytes(b'synthetic')
    rejected = False
    try:
        helpers['active_python_cache']()
    except RuntimeError:
        rejected = True
    check('nonempty prefix rejected', rejected)
    # This file is an owned synthetic fixture, never an installed runtime cache.
    (prefix / 'cached.pyc').unlink()
    fake_sys.dont_write_bytecode = False
    rejected = False
    try:
        helpers['active_python_cache']()
    except RuntimeError:
        rejected = True
    check('missing no-write launch guard rejected', rejected)
    fake_sys.dont_write_bytecode = True
    fake_sys.pycache_prefix = 'different-prefix'
    rejected = False
    try:
        helpers['active_python_cache']()
    except RuntimeError:
        rejected = True
    check('interpreter prefix/environment disagreement rejected', rejected)
    fake_sys.pycache_prefix = str(prefix)
    command = helpers['namespace_command'](Path('/selected/input'), Path('/selected/work'), prefix, ['python', 'observer.py'])
    check('namespace command carries empty-prefix/no-write/user-site guards',
          all(value in command for value in ['--net', '--mount', '-i', 'PYTHONDONTWRITEBYTECODE=1',
              'PYTHONNOUSERSITE=1', 'PYTHONUNBUFFERED=1', 'PYTHONPYCACHEPREFIX=' + str(prefix)]))
    before = {name: sha(raw) for name, raw in captured.items()}
    after = {name: sha((ROOT / name).read_bytes()) for name in captured}
    check('all reviewed source bytes unchanged', before == after)
    report = {'status': 'SYNTHETIC_CONTROLS_PASS' if all(row['pass'] for row in rows) else 'SYNTHETIC_CONTROL_FAILURE',
              'scope': 'Extracted pure helper checks only, not a process-launch or proof run', 'checks': rows,
              'compilerInvocations': 0, 'solverInvocations': 0, 'wslInvocations': 0,
              'selections': selections, 'sourceHashesBefore': before, 'sourceHashesAfter': after,
              'reviewerSha256': sha(Path(__file__).read_bytes())}
    output = folder / 'result.json'
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'result': str(output), 'sha256': sha(output.read_bytes()), 'status': report['status'], 'checks': len(rows)}, indent=2))
    return 0 if all(row['pass'] for row in rows) else 1


if __name__ == '__main__':
    raise SystemExit(main())
