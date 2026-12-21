"""Private shadow replay through the ordinary document-frequency kernel."""
import argparse
from array import array
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import fcntl
from itertools import permutations
import json
from pathlib import Path
from random import Random
import sqlite3
from statistics import median
import sys
from time import perf_counter_ns, process_time_ns


UNION_QUERY = ('SELECT count(*), count(DISTINCT rowid >> 32) FROM terms '
               'WHERE terms MATCH ?')
PHRASE_QUERY = 'SELECT json_group_array(rowid) FROM terms WHERE terms MATCH ?'
EXTRAS = ('placebo', 'genome', 'biomarker', 'cohort', 'oxidative stress', 'survival',
          'metabolism', 'biopsy', 'clinical trial', 'therapy', 'tissue', 'protein expression')


def stamp(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def sidecar_stamps(path):
    return tuple(stamp(sidecar) if sidecar.exists() else None
                 for sidecar in (Path(str(path) + '-wal'), Path(str(path) + '-shm')))


def snapshot(path):
    return stamp(path), sidecar_stamps(path)


def readonly(path, kb):
    db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('PRAGMA query_only=ON')
    db.execute('PRAGMA temp_store=FILE')
    db.execute(f'PRAGMA cache_size=-{kb}')
    db.execute('BEGIN')
    return db


def supports_size(values):
    if isinstance(values, (list, tuple)):
        return sys.getsizeof(values) + sum(supports_size(value) for value in values)
    if isinstance(values, dict):
        return sys.getsizeof(values) + sum(sys.getsizeof(key) + supports_size(value)
                                           for key, value in values.items())
    return sys.getsizeof(values)


class Cache:
    def __init__(self, limit):
        self.limit = limit
        self.data = OrderedDict()
        self.sizes = {}
        self.bytes = 0
        self.high = 0

    def get(self, key):
        value = self.data.get(key)
        if value is not None:
            self.data.move_to_end(key)
        return value

    def put(self, key, value):
        size = sys.getsizeof(key) + supports_size(value)
        if size > self.limit:
            return
        while self.bytes + size > self.limit:
            oldest, _ = self.data.popitem(last=False)
            self.bytes -= self.sizes.pop(oldest)
        self.data[key] = value
        self.sizes[key] = size
        self.bytes += size
        self.high = max(self.high, self.bytes)

    def clear(self):
        self.data.clear()
        self.sizes.clear()
        self.bytes = 0


class UnionProxy:
    def __init__(self, connection, replay):
        self.connection = connection
        self.replay = replay

    def execute(self, sql, parms=()):
        if sql == UNION_QUERY:
            if self.replay.arm == 'passage_bits':
                return self
            self.replay.counters['union_fts'] += 1
        elif sql.startswith('SELECT rowid FROM terms'):
            self.replay.counters['witness_fts'] += 1
        return self.connection.execute(sql, parms)

    def fetchone(self):
        return self.replay.counts


class Replay:
    def __init__(self, module, path, files, arm, threads, memo_bytes, whole_bytes):
        self.module = module
        self.path = path
        self.files = files
        self.arm = arm
        self.threads = threads
        self.whole = Cache(whole_bytes)
        self.memo = Cache(memo_bytes)
        self.original_postings = module.postings
        self.counters = dict(whole_hits=0, phrase_hits=0, phrase_fts=0, union_fts=0,
                             witness_fts=0, witness_reads=0, index_maps=0)
        self.disk = snapshot(path)
        self.owner = object()
        self.epoch = 0
        self.floor = 0
        self.offsets = None

    def rebind(self, epoch, path=None):
        assert epoch > self.epoch
        if path is not None:
            self.path = path
            self.disk = snapshot(path)
        self.epoch = epoch
        self.whole.clear()
        self.memo.clear()
        self.offsets = None

    def authorize(self, owner, epoch, allowed):
        if owner is not self.owner or epoch != self.epoch or not allowed or snapshot(self.path) != self.disk:
            raise PermissionError('inactive local snapshot')

    def doc_postings(self, db, path, groups, readers):
        values = {g: self.memo.get(g) for g in groups}
        pending = [g for g in groups if values[g] is None]
        self.counters['phrase_fts'] += len(pending)
        self.counters['phrase_hits'] += len(groups) - len(pending)
        for g, ids in zip(pending, self.original_postings(db, path, pending, min(readers, len(pending) or 1)), strict=True):
            value = array('I', ids)
            self.memo.put(g, value)
            values[g] = value
        return iter(values.values())

    def maps(self, db):
        if self.offsets is not None:
            return
        offsets, total = array('I', [0, 0]), 0
        for doc, count in db.execute('SELECT id,passages FROM docs ORDER BY id'):
            if doc != len(offsets) - 1 or not isinstance(count, int) or count < 1:
                raise ValueError('local packed arm requires a dense complete snapshot')
            total += count
            offsets.append(total)
        self.floor = max(self.floor, sys.getsizeof(offsets))
        self.offsets = offsets
        self.counters['index_maps'] += 1

    def pack(self, db, group):
        (data,) = db.execute(PHRASE_QUERY, (group,)).fetchone()
        offsets = self.offsets
        sb = bytearray((offsets[-1] + 7) // 8)
        ds = bytearray((len(offsets) + 7) // 8)
        docs = array('I')
        prior = 0
        for row in json.loads(data):
            doc, slot = divmod(row, 1 << 32)
            if not (0 < doc < len(offsets) - 1 and 1 <= slot <= offsets[doc+1] - offsets[doc]):
                raise ValueError('unexpected local posting')
            pos = offsets[doc] + slot - 1
            sb[pos >> 3] |= 1 << (pos & 7)
            if doc != prior:
                bit = 1 << (doc & 7)
                if not ds[doc >> 3] & bit:
                    docs.append(doc)
                    ds[doc >> 3] |= bit
                prior = doc
        return docs, int.from_bytes(ds, 'little'), int.from_bytes(sb, 'little')

    def bit_postings(self, db, groups):
        self.maps(db)
        values = {g: self.memo.get(g) for g in groups}
        pending = [g for g in groups if values[g] is None]
        self.counters['phrase_fts'] += len(pending)
        self.counters['phrase_hits'] += len(groups) - len(pending)
        if len(pending) < 2 or self.threads == 1:
            computed = [self.pack(db, g) for g in pending]
        else:
            expected = db.execute('SELECT stamp FROM snapshot').fetchone()

            def task(group):
                with closing(readonly(self.path, 4096)) as conn:
                    if conn.execute('SELECT stamp FROM snapshot').fetchone() != expected:
                        raise PermissionError('inactive local snapshot')
                    return self.pack(conn, group)

            with ThreadPoolExecutor(max_workers=min(self.threads, len(pending))) as pool:
                computed = list(pool.map(task, pending))
        for g, value in zip(pending, computed, strict=True):
            self.memo.put(g, value)
            values[g] = value
        doc_mask = passage_mask = 0
        for _, documents, spans in values.values():
            doc_mask |= documents
            passage_mask |= spans
        self.counts = passage_mask.bit_count(), doc_mask.bit_count()
        return [item[0] for item in values.values()]

    def query(self, phrases, owner, epoch, allowed=True):
        self.authorize(owner, epoch, allowed)
        plan = dict(kind='search', table='*', comparison='frequency', terms=' OR '.join(f'"{phrase}"' for phrase in phrases))
        groups = tuple(self.module.parse(plan))
        key = plan['terms']
        cached = self.whole.get(key)
        if cached is not None:
            self.counters['whole_hits'] += 1
            return cached
        output = dict(warnings=[], citations=[], complete=True)
        old = self.module.postings
        with closing(readonly(self.path, 16384)) as db:
            try:
                proxy = UnionProxy(db, self)
                if self.arm == 'document_ids':
                    self.module.postings = self.doc_postings
                elif self.arm == 'passage_bits':
                    packed = self.bit_postings(db, groups)
                    self.module.postings = lambda *_: iter(packed)
                else:
                    self.counters['phrase_fts'] += len(groups)
                self.module.distribution(proxy, self.path, self.files, plan, output, self.threads)
            finally:
                self.module.postings = old
        self.authorize(owner, epoch, allowed)
        self.counters['witness_reads'] += len(output['citations'])
        self.whole.put(key, output)
        return output


def cases(phrases):
    a, b, c, d = phrases
    e, f, g, h, i, j, k, l, m, n, o, p = EXTRAS
    return {
        'overlap': [(a,b,c,d), (a,b,c), (a,b,d), (b,c,d), (a,c,d), (a,b), (a,c),
                    (a,b,c,d), (d,a,b,c), (c,b,a), (d,c,b), (a,b)],
        'disjoint': [(a,b),(c,d),(e,f),(g,h),(i,j),(k,l),(m,n),(o,p)],
        'repeat_and_permute': [(a,b,c,d)] * 4 + [(d,c,b,a)] * 3 + [(a,b,c,d)],
        'revision': [(a,b,c,d), (a,b), (a,c), None, (a,b,c,d), (a,b), (a,c)],
    }


def exercise(module, path, files, requests, arm, args):
    replay = Replay(module, path, files, arm, args.threads, args.memo_mib << 20, args.whole_mib << 20)
    answers, times = [], []
    start = perf_counter_ns()
    cpu = process_time_ns()
    for case in requests:
        if case is None:
            replay.rebind(replay.epoch + 1)
            continue
        tick = perf_counter_ns()
        answers.append(replay.query(case, replay.owner, replay.epoch))
        times.append((perf_counter_ns() - tick) / 1e6)
    wall_ms = (perf_counter_ns() - start) / 1e6
    cpu_ms = (process_time_ns() - cpu) / 1e6
    deny_paths = ((object(), replay.epoch, True), (replay.owner, replay.epoch - 1, True),
                  (replay.owner, replay.epoch, False))
    pre_denial = dict(replay.counters)
    for context in deny_paths:
        try:
            replay.query(requests[0], *context)
        except PermissionError:
            pass
        else:
            raise AssertionError('inadmissible answer was returned')
    assert pre_denial == replay.counters
    return answers, dict(wall_ms=wall_ms, cpu_ms=cpu_ms, per_ms=times, **replay.counters,
                         memo_bytes=replay.memo.high + replay.floor, whole_bytes=replay.whole.high,
                         denials=len(deny_paths))


def comparable(result):
    # The evidence and witness objects must be identical. Reader count is
    # operational metadata and can only depend on the supplied query semantics.
    return result


def changed_source_control(module, fixtures, args):
    old, new = ((fixtures / name).resolve(strict=True) for name in ('before.sqlite', 'after.sqlite'))
    files = [(i, dict(name=f'fixture-{i}.txt')) for i in range(4)]
    args_for_query = ('alpha', 'beta')
    expected = None
    for arm in ('whole_only', 'document_ids', 'passage_bits'):
        replay = Replay(module, old, files, arm, args.threads, args.memo_mib << 20, args.whole_mib << 20)
        prior = replay.query(args_for_query, replay.owner, 0)
        assert replay.query(args_for_query, replay.owner, 0) == prior
        assert prior['frequency']['counts'] == [2, 3]
        before = dict(replay.counters)
        replay.path = new
        try:
            replay.query(args_for_query, replay.owner, 0)
        except PermissionError:
            pass
        else:
            raise AssertionError('a stale source used a warm answer')
        assert replay.counters == before
        replay.rebind(1, new)
        try:
            replay.query(args_for_query, replay.owner, 0)
        except PermissionError:
            pass
        else:
            raise AssertionError('an expired epoch was accepted')
        assert replay.counters == before
        current = replay.query(args_for_query, replay.owner, 1)
        assert current['frequency']['counts'] == [3, 1]
        assert prior['rows'] != current['rows'] and prior['citations'] != current['citations']
        assert current == replay.query(args_for_query, replay.owner, 1)
        if expected is None:
            expected = prior, current
        else:
            assert expected == (prior, current)
    return {'arms': 3, 'before_counts': [2, 3], 'after_counts': [3, 1],
            'exact_before_and_after': True, 'denials_before_cache': 6}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--repo', type=Path, required=True)
    cli.add_argument('--runtime', type=Path, required=True, help='existing Worker Python packages')
    cli.add_argument('--bench', type=Path, default=Path.home() / 'SOULDEX-Bench')
    cli.add_argument('--threads', type=int, choices=range(1, 5), default=4)
    cli.add_argument('--rounds', type=int, default=3)
    cli.add_argument('--memo-mib', type=int, default=8)
    cli.add_argument('--whole-mib', type=int, default=8)
    cli.add_argument('--fixtures', type=Path)
    cli.add_argument('--controls-only', action='store_true')
    cli.add_argument('--scenarios', nargs='+', default=['overlap', 'disjoint', 'repeat_and_permute', 'revision'])
    args = cli.parse_args()
    if min(args.rounds, args.memo_mib, args.whole_mib) < 1:
        cli.error('rounds and cache limits must be positive')
    sys.path.insert(0, str(args.repo / 'apps' / 'desktop' / 'scripts'))
    sys.path.append(str(args.runtime.resolve(strict=True)))
    import data_frequency

    control = changed_source_control(data_frequency, args.fixtures, args) if args.fixtures else None
    if args.controls_only:
        if control is None:
            cli.error('--controls-only requires --fixtures')
        print(json.dumps(control, indent=2))
        return
    base = args.bench.resolve(strict=True)
    path = base / 'worker-50d' / 'collection-2.sqlite'
    descriptor = json.loads((base / 'frequency-50d-matrix.json').read_text())
    phases = cases(tuple(descriptor['phrases']))
    with (base / 'acquisition.lock').open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        before = snapshot(path)
        with closing(readonly(path, 4096)) as db:
            if db.execute('SELECT stamp FROM snapshot').fetchone() is None:
                raise ValueError('incomplete snapshot')
            files = [(slot, dict(name=f'record-{ordinal}.pdf'))
                     for ordinal, (slot,) in enumerate(db.execute('SELECT slot FROM docs ORDER BY slot'))]
        assert len(files) == descriptor['documents'] == 17948
        results = []
        seeds = Random(681302)
        for scenario in args.scenarios:
            requests = phases[scenario]
            balanced = list(permutations(('whole_only', 'document_ids', 'passage_bits')))
            for iteration in range(args.rounds):
                if iteration % len(balanced) == 0:
                    seeds.shuffle(balanced)
                order = balanced[iteration % len(balanced)]
                reference = None
                seen = {}
                for arm in order:
                    answers, metrics = exercise(data_frequency, path, files, requests, arm, args)
                    parity = [comparable(answer) for answer in answers]
                    if reference is None:
                        reference = parity
                    elif reference != parity:
                        for index, (left, right) in enumerate(zip(reference, parity, strict=True)):
                            if left != right:
                                keys = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
                                raise AssertionError(f'{scenario} {arm} {index} parity fields: {keys}')
                    seen[arm] = metrics
                if scenario != 'disjoint' and requests[0] == tuple(descriptor['phrases']):
                    target = reference[0]
                    assert target['frequency']['counts'] == descriptor['counts']
                    assert target['frequency']['byMatches'] == descriptor['byMatches']
                    assert [int(row[1]) for row in target['rows']] == descriptor['histogram']
                    assert int(target['matched']) == descriptor['matches']
                    assert all(target['coverage'][field] == descriptor[field]
                               for field in ('documents', 'sections', 'passages'))
                assert snapshot(path) == before
                results.append(dict(scenario=scenario, iteration=iteration, order=order, arms=seen))
    summary = {}
    for scenario in args.scenarios:
        rows = [r['arms'] for r in results if r['scenario'] == scenario]
        summary[scenario] = {arm: dict(median_ms=median(r[arm]['wall_ms'] for r in rows),
                                       median_cpu_ms=median(r[arm]['cpu_ms'] for r in rows),
                                       max_phase_memo_bytes=max(r[arm]['memo_bytes'] for r in rows),
                                       requests=len(rows[0][arm]['per_ms']),
                                       first_round_counts={k: v for k, v in rows[0][arm].items()
                                                           if k in ReplayCountKeys})
                             for arm in rows[0]}
    print(json.dumps(dict(documents=len(files), sqlite=sqlite3.sqlite_version,
                          threads=args.threads, rounds=results, summary=summary,
                          changed_source=control), indent=2))


ReplayCountKeys = {'whole_hits', 'phrase_hits', 'phrase_fts', 'union_fts', 'witness_fts',
                   'witness_reads', 'denials', 'index_maps'}


if __name__ == '__main__':
    main()
