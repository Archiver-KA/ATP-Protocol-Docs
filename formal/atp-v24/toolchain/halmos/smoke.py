"""Version/help and namespace smoke only. No Solidity build or proof is run."""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LINUX = Path('/home/orina/.local/share/atp-halmos-v24')
TOOLS = ROOT / '.audit-tools/halmos-v24-tools'
VENV = LINUX / 'venv'


def main() -> None:
    runs = []

    def run(name: str, arguments: list[str]) -> str:
        result = subprocess.run(arguments, cwd=HERE, text=True, capture_output=True, timeout=120)
        runs.append({'name': name, 'command': arguments, 'exitCode': result.returncode,
                     'stdout': result.stdout, 'stderr': result.stderr})
        if result.returncode:
            raise RuntimeError(f'{name}: {result.stderr or result.stdout}')
        return result.stdout

    prefix = ['unshare', '--user', '--map-root-user', '--net', '--', 'env', '-i',
              f'PATH={VENV}/bin:{TOOLS}:/usr/bin:/bin', 'LANG=C.UTF-8',
              'PYTHONNOUSERSITE=1', 'PYTHONDONTWRITEBYTECODE=1', 'PYTHON_DOTENV_DISABLED=1']
    try:
        run('halmos-version', ['bash', str(HERE / 'run-offline.sh'), '--version'])
        help_text = run('halmos-help', ['bash', str(HERE / 'run-offline.sh'), '--help'])
        (HERE / 'halmos-help.txt').write_text(help_text, encoding='utf-8')
        # Keep the full help separately instead of repeating it in smoke.json.
        runs[-1]['stdout'] = '<see halmos-help.txt>'
        run('python-version', prefix + [str(VENV / 'bin/python'), '--version'])
        run('z3-version', prefix + [str(VENV / 'bin/z3'), '--version'])
        run('forge-version', prefix + [str(TOOLS / 'forge'), '--version'])
        run('solc-version', prefix + [str(TOOLS / 'solc-0.8.24'), '--version'])
        links = json.loads(run('isolated-links', prefix + ['/usr/sbin/ip', '-j', 'link']))
        routes = json.loads(run('isolated-routes', prefix + ['/usr/sbin/ip', '-j', 'route']))
        if [link['ifname'] for link in links] != ['lo'] or routes:
            raise RuntimeError('Unexpected network interface or route in namespace')
        status = 'PASS_VERSION_HELP_AND_NETWORK_NAMESPACE_ONLY'
    except Exception as error:
        status = 'FAIL'
        runs.append({'error': str(error)})
    report = {'generatedAt': datetime.now(timezone.utc).isoformat(), 'status': status,
              'linuxInstallPath': str(LINUX), 'sourceBuildsRun': 0, 'proofsRun': 0, 'runs': runs}
    (HERE / 'smoke.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if status == 'FAIL':
        raise SystemExit(json.dumps(runs[-1]))
    files = []
    symlinks = []
    for directory in (VENV, LINUX / 'python', TOOLS):
        for path in sorted(directory.rglob('*')):
            if path.is_symlink():
                symlinks.append({'path': str(path), 'target': str(path.readlink()),
                                 'resolvedTarget': str(path.resolve())})
            if path.is_file() and '__pycache__' not in path.parts and not path.is_symlink():
                with path.open('rb') as source:
                    digest = hashlib.file_digest(source, 'sha256').hexdigest()
                files.append({'path': str(path), 'sizeBytes': path.stat().st_size, 'sha256': digest})
    (HERE / 'installed-files.json').write_text(json.dumps(files, indent=2) + '\n', encoding='utf-8')
    (HERE / 'installed-symlinks.json').write_text(json.dumps(symlinks, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': status, 'versionAndNamespaceChecks': len(runs),
                      'hashedInstalledFiles': len(files)}))


if __name__ == '__main__':
    main()
