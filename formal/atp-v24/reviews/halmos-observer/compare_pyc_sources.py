"""Read-only cache/source code-object comparison using the selected interpreter."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import marshal
from pathlib import Path
import re
import types
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = Path('/home/orina/.local/share/atp-halmos-v24')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def code_tree(value):
    if isinstance(value, types.CodeType):
        return {'code': {name: code_tree(getattr(value, name)) for name in dir(value)
                         if name.startswith('co_') and not callable(getattr(value, name))}}
    if isinstance(value, (tuple, list)):
        return {type(value).__name__: [code_tree(x) for x in value]}
    if isinstance(value, (set, frozenset)):
        entries = [code_tree(x) for x in value]
        return {type(value).__name__: sorted(entries, key=lambda x: json.dumps(x, sort_keys=True))}
    if isinstance(value, bytes):
        return {'bytes': value.hex()}
    return {type(value).__name__: repr(value)}


def encoded(value):
    return json.dumps(code_tree(value), sort_keys=True, separators=(',', ':')).encode()


def caches():
    return sorted(p for base in [BASE / 'python', BASE / 'venv'] for p in base.rglob('*.pyc'))


def main():
    pins_path = ROOT / 'formal/atp-v24/toolchain/halmos/installed-files.json'
    pins_raw = pins_path.read_bytes()
    pins = {x['path']: x['sha256'] for x in json.loads(pins_raw)}
    items, bindings = [], {}
    paths = caches()
    for cache in paths:
        row = {'cache': str(cache)}
        try:
            raw = cache.read_bytes()
            bindings[str(cache)] = sha(raw)
            source = Path(importlib.util.source_from_cache(str(cache)))
            source_raw = source.read_bytes()
            bindings[str(source)] = sha(source_raw)
            code = marshal.loads(raw[16:])
            if not isinstance(code, types.CodeType):
                raise ValueError('Cache does not contain a code object')
            match = re.search(r'\.opt-([0-2])\.pyc$', cache.name)
            optimization = int(match[1]) if match else 0
            expected = compile(source_raw, code.co_filename, 'exec', flags=0, dont_inherit=True, optimize=optimization)
            native_tree, source_tree = encoded(code), encoded(expected)
            row.update({'cacheSha256': sha(raw), 'source': str(source), 'sourceSha256': sha(source_raw),
                        'sourceMatchesInstalledPin': pins.get(str(source)) == sha(source_raw),
                        'magicMatchesInterpreter': raw[:4] == importlib.util.MAGIC_NUMBER,
                        'headerFlags': int.from_bytes(raw[4:8], 'little'), 'optimization': optimization,
                        'cachedCompileFilename': code.co_filename, 'recursiveCodeObjectEquality': native_tree == source_tree,
                        'cacheCodeTreeSha256': sha(native_tree), 'compiledSourceCodeTreeSha256': sha(source_tree)})
        except Exception as error:
            row['error'] = repr(error)
        items.append(row)
    changes = [name for name, pin in bindings.items() if sha(Path(name).read_bytes()) != pin]
    set_changed = paths != caches()
    report = {'scope': 'Read-only current cache versus pinned source code-object equivalence, not past process module-load attestation',
              'observedAtUtc': datetime.now(timezone.utc).isoformat(), 'interpreter': sys.executable,
              'interpreterVersion': sys.version, 'method': 'Compile pinned source using same interpreter, cache optimization suffix and cached co_filename; recursively compare every noncallable co_* attribute and constants. No module body executed and no pyc written.',
              'installedSourceManifestSha256': sha(pins_raw), 'cacheCount': len(items), 'items': items,
              'bindingChanges': changes, 'cachePathSetChanged': set_changed,
              'runnerSha256': sha(Path(__file__).read_bytes())}
    report['allCurrentCachesMatchPinnedSources'] = not changes and not set_changed and all(
        item.get('sourceMatchesInstalledPin') and item.get('magicMatchesInterpreter') and item.get('recursiveCodeObjectEquality')
        for item in items)
    folder = HERE / 'cache-source-comparisons' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    output = folder / 'result.json'
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'evidence': str(output), 'sha256': sha(output.read_bytes()), 'cacheCount': len(items),
                      'allCurrentCachesMatchPinnedSources': report['allCurrentCachesMatchPinnedSources'],
                      'exceptions': [x for x in items if not (x.get('sourceMatchesInstalledPin') and x.get('magicMatchesInterpreter') and x.get('recursiveCodeObjectEquality'))]}, indent=2))
    return 0 if report['allCurrentCachesMatchPinnedSources'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
