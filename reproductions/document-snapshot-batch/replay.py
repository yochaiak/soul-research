"""Measure exact frequency plans known before a single immutable-snapshot group starts."""

import argparse
import hashlib
import itertools
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from statistics import median
from threading import Timer
from time import perf_counter_ns


HERE = Path(__file__).resolve().parent
VOLATILE = {'elapsedMs', 'peakBytes', 'ingestMs', 'indexBytes'}


def write_fixture(root, count):
    content = ('alpha beta', 'gamma delta', 'epsilon zeta', 'eta theta', 'alpha gamma',
               'beta gamma eta', 'epsilon beta', 'theta zeta delta', 'delta alpha theta',
               'unrelated words')
    for ordinal in range(count):
        words = content[(ordinal * 13 + ordinal // 13) % len(content)]
        (root / f'case-{ordinal:04d}.txt').write_text(f'Source {ordinal}\n{words}\n', encoding='utf-8')


def snapshot(root):
    files = []
    for path in sorted(root.glob('*.txt')):
        raw = path.read_bytes()
        observed = path.stat()
        files.append({'name': path.name, 'path': str(path), 'bytes': observed.st_size,
                      'version': hashlib.sha256(raw).hexdigest()})
    version = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    return files, version


def plan(words):
    return dict(kind='search', table='*', comparison='frequency',
                terms=' OR '.join('"' + word + '"' for word in words), filters=[])


def request_header(files, version, cache):
    return dict(op='query', version=version, batch=32768, skipped=0, threads=1, memory=128 * 1024 * 1024,
                manifest=dict(count=len(files), pdf=False, formats=['txt']), cache=str(cache), scratch=str(cache))


def call(common, plans, files, mode, scripts, runtime, *, truncate=False):
    raw = dict(common, plan=plans[0]) if mode == 'single' else dict(common=common, plans=plans)
    with subprocess.Popen(['/usr/bin/sandbox-exec', '-p', '(version 1)(allow default)(deny network*)',
                           sys.executable, '-IBS', str(HERE / 'worker.py'), mode, str(scripts), str(runtime)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        deadline = Timer(30, proc.kill)
        deadline.start()
        try:
            proc.stdin.write(json.dumps(raw).encode() + b'\n')
            proc.stdin.flush()
            results, errors, manifests, manifest_bytes = [], [], 0, 0
            for line in proc.stdout:
                row = json.loads(line)
                if row.get('requestManifest') is True:
                    assert row['namesOnly'] is False and manifests == 0
                    manifests += 1
                    encoded = b''.join(json.dumps(files[i:i+256]).encode() + b'\n' for i in range(0, len(files), 256))
                    if truncate:
                        encoded = encoded[:len(encoded) // 2]
                    proc.stdin.write(encoded)
                    proc.stdin.close()
                    manifest_bytes = len(encoded)
                elif row.get('result') is not None:
                    result = row['result']
                    assert result['version'] == common['version']
                    results.append({k: v for k, v in result.items() if k not in VOLATILE})
                elif row.get('error'):
                    errors.append(row['error'])
            assert proc.wait() == 0
        finally:
            if proc.poll() is None:
                proc.kill()
            deadline.cancel()
    return results, errors, manifests, manifest_bytes


def verify_current(source, version):
    if snapshot(source)[1] != version:
        raise ValueError('data_changed')


def repeat(source, cache, plans, mode, scripts, runtime):
    files, version = snapshot(source)
    common = request_header(files, version, cache)
    started = perf_counter_ns()
    jobs = [[plan] for plan in plans] if mode == 'single' else [plans]
    results, manifests, manifest_bytes = [], 0, 0
    for group in jobs:
        answers, errors, count, sent = call(common, group, files, mode, scripts, runtime)
        assert not errors and len(answers) == len(group)
        results.extend(answers)
        manifests += count
        manifest_bytes += sent
    elapsed = perf_counter_ns() - started
    verify_current(source, version)
    return results, dict(worker_ns=elapsed, processes=len(jobs), manifests=manifests,
                         manifest_bytes=manifest_bytes, whole_answer_hits=sum(r['cached'] for r in results))


def changed_source(work, queries, scripts, runtime):
    source, cache = work / 'source-change', work / 'change-cache'
    source.mkdir(mode=0o700)
    cache.mkdir(mode=0o700)
    write_fixture(source, 12)
    files, version = snapshot(source)
    held, errors, _, _ = call(request_header(files, version, cache), queries, files, 'group', scripts, runtime)
    assert len(held) == len(queries) and not errors
    with (source / 'case-0000.txt').open('a', encoding='utf-8') as handle:
        handle.write('alpha gamma changed\n')
    try:
        verify_current(source, version)
    except ValueError:
        return True
    raise AssertionError('publication gate accepted a superseded group')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--repo', type=Path, required=True)
    cli.add_argument('--runtime', type=Path, required=True)
    cli.add_argument('--work', type=Path, required=True)
    cli.add_argument('--docs', type=int, default=512)
    cli.add_argument('--pairs', type=int, default=8)
    args = cli.parse_args()
    if not 1 <= args.docs <= 10_000 or not 1 <= args.pairs <= 50:
        cli.error('bounded positive document and pair counts required')
    scripts = (args.repo / 'apps/desktop/scripts').resolve(strict=True)
    runtime = args.runtime.resolve(strict=True)
    work = Path(tempfile.mkdtemp(prefix='group-proof-', dir=args.work.resolve(strict=True)))
    source, cold, group = work / 'source', work / 'one', work / 'group'
    for directory in (source, cold, group):
        directory.mkdir(mode=0o700)
    write_fixture(source, args.docs)
    distinct = [plan(words) for words in itertools.islice(itertools.combinations(
        ('alpha', 'beta', 'gamma', 'delta', 'epsilon', 'zeta', 'eta', 'theta'), 2), 8)]
    seed_plan = plan(('theta',))
    repeat(source, cold, [seed_plan], 'single', scripts, runtime)
    repeat(source, group, [seed_plan], 'group', scripts, runtime)
    files, version = snapshot(source)
    invalid = call(request_header(files, version, group), distinct, files, 'group', scripts, runtime, truncate=True)
    assert invalid[0] == [] and invalid[1] == ['data_invalid']
    rejected = call(request_header(files, version, group), [distinct[0], {'kind': 'overview'}],
                    files, 'group', scripts, runtime)
    assert rejected[0] == [] and rejected[1] == ['data_invalid']
    superseded_refused = changed_source(work, distinct[:2], scripts, runtime)

    reports = []
    for label, queries in [('single', distinct[:1]), ('two', distinct[:2]), ('four', distinct[:4]),
                           ('eight', distinct), ('all_hits', [seed_plan] * 8)]:
        for trial in range(args.pairs):
            metrics, canonical = {}, None
            order = ('single', 'group') if trial % 2 == 0 else ('group', 'single')
            for mode in order:
                directory = group if mode == 'group' else cold
                # Every workload except the repeated existing plan starts with
                # cold answers and the same validated warm index.
                if label != 'all_hits':
                    for old in directory.glob('answer-*.json'):
                        old.unlink()
                answers, metrics[mode] = repeat(source, directory, queries, mode, scripts, runtime)
                if canonical is None:
                    canonical = answers
                else:
                    assert answers == canonical, ('frequency result or ordered witness drift', label, trial)
            reports.append(dict(case=label, trial=trial, order=order, **metrics))
    verdict = {}
    for label in {row['case'] for row in reports}:
        pairs = [r for r in reports if r['case'] == label]
        verdict[label] = {'median_ms': {k: median(r[k]['worker_ns'] for r in pairs) / 1e6 for k in ('single','group')},
                          'paired_savings': median(1-r['group']['worker_ns']/r['single']['worker_ns'] for r in pairs)}
    print(json.dumps(dict(docs=args.docs, python=platform.python_version(), invalid_manifest_refused=True,
                          superseded_group_refused=superseded_refused,
                          source_receipt_matches=True, summary=verdict, paired=reports), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
