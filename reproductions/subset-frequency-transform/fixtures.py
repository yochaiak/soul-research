#!/usr/bin/env python3
"""Private fixture preparation. Real posting ordinals stay in the work directory."""
from array import array
import argparse
from contextlib import closing
import fcntl
import json
from pathlib import Path
from random import Random
import sqlite3
import struct
import sys
from time import perf_counter_ns


def write_fixture(path, docs, passages, doc_posts, pass_posts, plans):
    assert max(map(len, plans)) <= len(doc_posts) == len(pass_posts)
    with path.open('wb') as out:
        out.write(b'PRJ1')
        out.write(struct.pack('<IIII', len(doc_posts), docs, passages, len(plans)))
        for posting in (*doc_posts, *pass_posts, *plans):
            data = array('I', posting)
            assert data.itemsize == 4
            if sys.byteorder != 'little':
                data.byteswap()
            out.write(struct.pack('<I', len(data)))
            data.tofile(out)


def make_plans(seed, width, turns):
    rng = Random(seed)
    plans = []
    seen = set()
    while len(plans) < turns:
        choice = rng.sample(range(width), rng.randint(3, width-1))
        signature = tuple(sorted(choice))
        if signature in seen:
            continue
        seen.add(signature)
        plans.append(choice)
    return plans


def record(value, row, postings):
    while value:
        bit = value & -value
        postings[bit.bit_length()-1].append(row)
        value ^= bit


def synthetic(seed, width, docs, depth, structured):
    rng = Random(seed)
    pool = rng.sample(range(1, 1 << width), 22)
    doc = [array('I') for _ in range(width)]
    passages = [array('I') for _ in range(width)]
    for at in range(docs):
        membership = (rng.choice(pool) if rng.random() > 0.08 else 0) if structured else rng.getrandbits(width)
        record(membership, at, doc)
        for from_doc in range(depth):
            shape = membership if from_doc == 0 else membership & rng.getrandbits(width)
            record(shape, depth*at+from_doc, passages)
    for post in doc:
        rng.shuffle(post)
    return doc, passages


def snapshot(path):
    out = []
    for candidate in (path, Path(str(path)+'-shm'), Path(str(path)+'-wal')):
        if candidate.exists():
            st = candidate.stat()
            out.append((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns))
    return out


def real(bench, repo):
    sys.path.insert(0,str(repo/'apps/desktop/scripts'))
    import data_frequency as worker
    from data_corpus import cite, STRIDE
    archived = json.loads((bench/'frequency-50d-matrix.json').read_text())
    terms = tuple(dict.fromkeys((*archived['phrases'], 'genome', 'cohort', 'metabolism', 'biopsy',
                                'tissue', 'biomarker', 'survival', 'therapy')))
    assert len(terms) == 12
    index = bench/'worker-50d/collection-2.sqlite'

    def plan(active):
        return {'kind':'search', 'table':'*', 'comparison':'frequency',
                'terms':' OR '.join('"'+terms[i]+'"' for i in active)}

    with (bench/'acquisition.lock').open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        before = snapshot(index)
        with closing(sqlite3.connect(index.as_uri()+'?mode=ro',uri=True)) as db:
            for command in ('PRAGMA trusted_schema=OFF','PRAGMA query_only=ON','BEGIN'):
                db.execute(command)
            assert db.execute('SELECT stamp FROM snapshot').fetchone()
            documents = db.execute('SELECT id, slot, error FROM docs ORDER BY id').fetchall()
            assert len(documents) == 17_948 == archived['documents'] and all(row[2] is None for row in documents)
            (num_passages,) = db.execute('SELECT count(*) FROM terms').fetchone()
            slot = {doc:i for i,(doc,_,_) in enumerate(documents)}
            raw_postings, doc_postings = [], []
            row_ns, doc_ns = [], []
            for i in range(len(terms)):
                (group,) = worker.parse(plan((i,)))
                started = perf_counter_ns()
                (result,) = db.execute('SELECT json_group_array(rowid) FROM terms WHERE terms MATCH ?', (group,)).fetchone()
                matching_rows = json.loads(result)
                row_ns.append(perf_counter_ns()-started)
                started = perf_counter_ns()
                ordered = worker.identifiers(db, group)
                doc_ns.append(perf_counter_ns()-started)
                assert tuple(dict.fromkeys(row//STRIDE for row in matching_rows)) == tuple(ordered)
                doc_postings.append(array('I',(slot[ident] for ident in ordered)))
                raw_postings.append(matching_rows)
            distinct = dict.fromkeys(row for posting in raw_postings for row in posting)
            assert len(distinct) <= num_passages
            ordinals = dict(zip(distinct, range(len(distinct)), strict=True))
            pass_postings = [array('I',(ordinals[row] for row in posting)) for posting in raw_postings]
            checked = 0
            files = [(key, {'name':f'record-{i}.pdf'}) for i,(_,key,_) in enumerate(documents)]
            scanned = {doc for doc, in db.execute('SELECT doc FROM scan_attempts JOIN docs ON doc=docs.id WHERE error IS NULL')}
            original = tuple(range(len(archived['phrases'])))
            checks = [original, tuple(reversed(original)), original[:3],
                      *make_plans(521, len(terms), 9)]
            for active in checks:
                request = plan(active)
                expected = {'warnings':[], 'citations':[], 'complete':True}
                worker.distribution(db,index,files,request,expected,1)
                tags = [set(doc_postings[i]) for i in active]
                rank = dict.fromkeys(doc for i in active for doc in doc_postings[i])
                degrees = {doc:sum(doc in posted for posted in tags) for doc in rank}
                histogram = [len(documents)-len(rank)] + [0]*len(active)
                for degree in degrees.values():
                    histogram[degree] += 1
                assert histogram == [int(r[1]) for r in expected['rows']]
                assert len(set().union(*(pass_postings[i] for i in active))) == expected['coverage']['matchedPassages']
                counts, bins = [], []
                citations, refs = [], []
                for i,posted,group in zip(active,tags,worker.parse(request),strict=True):
                    by = [0]*len(active)
                    for doc in posted:
                        by[degrees[doc]-1] += 1
                    bins.append(by)
                    counts.append(len(posted))
                    eligible = (doc for doc in rank if doc in posted)
                    best = max(eligible, key=degrees.__getitem__,default=None)
                    if best is None:
                        refs.append(None)
                        continue
                    ident, key, _ = documents[best]
                    _, info = files[best]
                    (row,) = db.execute('SELECT rowid FROM terms WHERE terms MATCH ? AND rowid BETWEEN ? AND ? ORDER BY rowid LIMIT 1',
                                        (group,ident*STRIDE,(ident+1)*STRIDE-1)).fetchone()
                    evidence,_ = cite(db,row,key,info,worker.TOKEN.findall(group),group)
                    if ident in scanned:
                        evidence['ocr'] = True
                    if evidence not in citations:
                        citations.append(evidence)
                    refs.append(citations.index(evidence)+1)
                assert bins == expected['frequency']['byMatches'] and counts == expected['frequency']['counts']
                assert citations == expected['citations'] and refs == expected['frequency']['refs']
                if active == original:
                    assert bins == archived['byMatches'] and histogram == archived['histogram']
                checked += 1
        assert snapshot(index) == before
    return len(documents), num_passages, doc_postings, pass_postings, {
        'documents':len(documents), 'passages':num_passages, 'external_worker_checks':checked,
        'postings_sql_ms':round(sum(row_ns)/1e6,3), 'ordered_document_sql_ms':round(sum(doc_ns)/1e6,3)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('work',type=Path)
    cli.add_argument('--bench',type=Path)
    cli.add_argument('--repo',type=Path)
    opts = cli.parse_args()
    opts.work.mkdir(mode=0o700, parents=True, exist_ok=True)
    widths = (4,8,32,128,256)
    for family, clustered, seed in (('wide',True,91271),('irregular',False,15589)):
        n, depth = 17_948, 20
        doc, passages = synthetic(seed, 12, n, depth, clustered)
        plans = make_plans(seed+30,12,max(widths))
        for q in widths:
            write_fixture(opts.work/f'{family}-{q}.bin',n,n*depth,doc,passages,plans[:q])
    if opts.bench:
        assert opts.repo
        docs, passages, doc_p, pass_p, checks = real(opts.bench.resolve(),opts.repo.resolve())
        plans = make_plans(18832,12,max(widths))
        for q in widths:
            write_fixture(opts.work/f'pmc-{q}.bin',docs,passages,doc_p,pass_p,plans[:q])
        print(json.dumps(checks,indent=2))


if __name__ == '__main__':
    main()
