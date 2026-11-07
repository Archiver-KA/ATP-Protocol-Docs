"""Small isolated reproduction: no proof tools or installed module files changed."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import py_compile
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def main():
    directory = HERE / 'pyc-controls' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    directory.mkdir(parents=True, exist_ok=False)
    source = directory / 'review_cache_fixture.py'
    source.write_text("VALUE = 'A'\n")
    timestamp = int(source.stat().st_mtime)
    os.utime(source, (timestamp, timestamp))
    # Explicitly request a standard timestamp cache regardless of ambient policy.
    cache = directory / '__pycache__' / ('review_cache_fixture.' + sys.implementation.cache_tag + '.pyc')
    py_compile.compile(str(source), cfile=str(cache), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
    source.write_text("VALUE = 'B'\n")
    os.utime(source, (timestamp, timestamp))
    env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8', 'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    command = [sys.executable, '-B', '-c', 'import review_cache_fixture; print(review_cache_fixture.VALUE)']
    first = subprocess.run(command, cwd=directory, env=env, capture_output=True, text=True, check=True)
    prefix = directory / 'empty-cache-prefix'
    prefix.mkdir()
    second = subprocess.run(command, cwd=directory, env={**env, 'PYTHONPYCACHEPREFIX': str(prefix)}, capture_output=True, text=True, check=True)
    report = {'scope': 'Synthetic local Python cache binding demonstration only; installed packages unchanged',
              'sourceContent': source.read_text(), 'sourceSha256': hashlib.sha256(source.read_bytes()).hexdigest(),
              'cacheSha256': hashlib.sha256(cache.read_bytes()).hexdigest(), 'timestamp': timestamp,
              'command': command, 'controlledEnvironment': env,
              'noWritesExistingCacheStdout': first.stdout, 'freshPrefixStdout': second.stdout,
              'bytecodeWriteDisableDoesNotDisableCacheReads': first.stdout.strip() == 'A',
              'freshPrefixUsesBoundSource': second.stdout.strip() == 'B'}
    (directory / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'evidence': str(directory / 'result.json'), **{k: report[k] for k in ['bytecodeWriteDisableDoesNotDisableCacheReads', 'freshPrefixUsesBoundSource']}}, indent=2))
    return 0 if report['bytecodeWriteDisableDoesNotDisableCacheReads'] and report['freshPrefixUsesBoundSource'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
