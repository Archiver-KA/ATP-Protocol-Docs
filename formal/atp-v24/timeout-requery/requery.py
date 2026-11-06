"""Re-decide retained Halmos assertion queries that previously returned unknown/timeout.

Scope: reads the exact SMT-LIB files retained inside each run's ``work-artifacts.tar.gz``
(tmp/*-timeout/*.smt2), verifies the archive hash recorded by the run, and submits each
unchanged query to pinned solvers with a longer per-query limit. It never edits a query, a
retained run, a harness or production source. It runs no compiler, EVM or Halmos exploration.

Interpretation: ``unsat`` for a retained assertion query means that specific assertion
violation candidate is infeasible under Halmos's recorded symbolic model. ``sat`` means a
candidate counterexample exists in that model and requires concrete replay. ``unknown`` or a
timeout remains open. This lane cannot relabel the original Halmos run status.

Execute inside WSL with the pinned Halmos virtual environment:
    /home/orina/.local/share/atp-halmos-v24/venv/bin/python requery.py --timeout 900 --jobs 3
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNS = ROOT / 'formal/atp-v24/toolchain/halmos/runs'
VENV_BIN = Path('/home/orina/.local/share/atp-halmos-v24/venv/bin')
SCRATCH = Path('/home/orina/.local/share/atp-halmos-v24/requery-scratch')
RETAINED_RUNS = ('20260918T073138701317Z-vault', '20260920T141712110009Z-vault')
SOLVERS = {
    'yices': [str(VENV_BIN / 'yices-smt2')],
    'z3': [str(VENV_BIN / 'z3'), '-smt2', '-memory:1536'],
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha(path: Path) -> str:
    return sha(path.read_bytes())


def collect_queries() -> list[dict]:
    queries = []
    for run in RETAINED_RUNS:
        archive = RUNS / run / 'work-artifacts.tar.gz'
        recorded = json.loads((RUNS / run / 'artifact-hashes.json').read_text())
        archive_hash = file_sha(archive)
        if recorded.get('work-artifacts.tar.gz') != archive_hash:
            raise SystemExit(f'Retained archive hash mismatch for {run}')
        with tarfile.open(archive, 'r:gz') as tar:
            for member in sorted(tar.getmembers(), key=lambda m: m.name):
                if not (member.isfile() and member.name.endswith('.smt2')
                        and '-timeout/' in member.name):
                    continue
                data = tar.extractfile(member).read()
                target = SCRATCH / run / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                check = member.name.split('/')[1].rsplit('-', 2)[0]
                queries.append({'run': run, 'archiveSha256': archive_hash, 'member': member.name,
                                'check': check, 'bytes': len(data), 'sha256': sha(data),
                                'path': str(target)})
    return queries


def decide(query: dict, solver: str, timeout: int) -> dict:
    command = SOLVERS[solver] + [query['path']]
    started = time.monotonic()
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {'solver': solver, 'command': command, 'verdict': 'timeout',
                'seconds': round(time.monotonic() - started, 3), 'exitCode': None}
    elapsed = time.monotonic() - started
    lines = completed.stdout.strip().splitlines()
    first = lines[0].strip() if lines else ''
    verdict = first if first in ('sat', 'unsat', 'unknown') else 'error'
    return {'solver': solver, 'command': command, 'verdict': verdict, 'seconds': round(elapsed, 3),
            'exitCode': completed.returncode, 'stdoutSha256': sha(completed.stdout.encode()),
            'stdoutHead': completed.stdout[:400], 'stderrHead': completed.stderr[:400]}


def solve(query: dict, order: list[str], timeout: int) -> dict:
    if file_sha(Path(query['path'])) != query['sha256']:
        raise RuntimeError(f'Scratch query changed: {query["path"]}')
    attempts = []
    for solver in order:
        attempt = decide(query, solver, timeout)
        attempts.append(attempt)
        if attempt['verdict'] in ('sat', 'unsat'):
            break
    final = next((a['verdict'] for a in attempts if a['verdict'] in ('sat', 'unsat')), 'open')
    print(json.dumps({'member': query['member'], 'run': query['run'], 'final': final,
                      'attempts': [(a['solver'], a['verdict'], a['seconds']) for a in attempts]}),
          flush=True)
    return {**query, 'attempts': attempts, 'final': final}


def production_hashes() -> dict[str, str]:
    return {p.relative_to(ROOT).as_posix(): file_sha(p)
            for p in sorted((ROOT / 'src').rglob('*.sol'))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout', type=int, default=900)
    parser.add_argument('--jobs', type=int, default=3)
    parser.add_argument('--order', default='yices,z3')
    parser.add_argument('--only', default='',
                        help='Comma-separated "run:member" selectors; default selects every query')
    args = parser.parse_args()
    order = args.order.split(',')
    if not set(order) <= set(SOLVERS):
        raise SystemExit(f'Unknown solver in {order}')
    started = datetime.now(timezone.utc).isoformat()
    production_before = production_hashes()
    queries = collect_queries()
    if args.only:
        wanted = set(args.only.split(','))
        selected = [q for q in queries if f'{q["run"]}:{q["member"]}' in wanted]
        if len(selected) != len(wanted):
            raise SystemExit('Unknown or duplicate --only selector')
        queries = selected
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(lambda q: solve(q, order, args.timeout), queries))
    production_after = production_hashes()
    summary: dict[str, dict[str, int]] = {}
    for row in results:
        bucket = summary.setdefault(row['check'], {})
        bucket[row['final']] = bucket.get(row['final'], 0) + 1
    record = {
        'schemaVersion': 1,
        'startedAt': started,
        'completedAt': datetime.now(timezone.utc).isoformat(),
        'host': platform.platform(),
        'perQueryTimeoutSeconds': args.timeout,
        'parallelJobs': args.jobs,
        'selection': args.only.split(',') if args.only else 'ALL_RETAINED_TIMEOUT_QUERIES',
        'solverOrder': order,
        'solverBinaries': {name: {'path': cmd[0], 'sha256': file_sha(Path(cmd[0]))}
                           for name, cmd in SOLVERS.items()},
        'runnerSha256': file_sha(Path(__file__)),
        'productionSourceFiles': len(production_before),
        'productionSourceUnchanged': production_before == production_after,
        'queries': results,
        'summary': summary,
        'allResolvedUnsat': bool(results) and all(r['final'] == 'unsat' for r in results),
        'scope': ('Re-decides only the retained Halmos timeout assertion queries, unchanged. Does '
                  'not rerun path exploration, relabel the original runs, prove arbitrary token '
                  'behaviour, whole-protocol safety, deployed bytecode or close G5.'),
    }
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = HERE / 'runs' / stamp
    out.mkdir(parents=True, exist_ok=False)
    (out / 'result.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    (out / 'runner-snapshot.py').write_bytes(Path(__file__).read_bytes())
    print(json.dumps({'out': str(out), 'summary': summary,
                      'allResolvedUnsat': record['allResolvedUnsat']}))


if __name__ == '__main__':
    os.umask(0o022)
    main()

