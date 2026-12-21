"""Exact document-frequency projections from acquired membership atoms."""

import argparse
from collections import OrderedDict
from contextlib import closing
from contextlib import closing
from itertools import permutations, product
import json
from pathlib import Path
from random import Random
import sqlite3
from statistics import median
import sys
from time import perf_counter_ns, process_time_ns

ARMS = ("posting_walk", "bitplane_memo", "learned_partition", "representatives")
PARTITION_LIMIT = 256
PARTITION_BYTES = 1 << 20
PLAN_LIMIT = 48


def one_index(bit):
    return (bit & -bit).bit_length() - 1


def activated(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


class Snapshot:
    def __init__(self, population, postings):
        self.population = tuple(population)
        self.postings = postings
        self.token = object()
        self.current = True

    def authorize(self, token, phrases):
        if (not self.current or token is not self.token or not phrases
                or len(phrases) != len(set(phrases))
                or any(p not in self.postings for p in phrases)):
            raise PermissionError("scope changed or phrase unavailable")


class PostingWalk:
    """Conventional report semantics of the original ordered postings walk."""

    def __init__(self, source):
        self.population = len(source.population)
        self.source = source

    def query(self, token, phrases):
        self.source.authorize(token, phrases)
        masks = {}
        counts = []
        for j, phrase in enumerate(phrases):
            posting = self.source.postings[phrase]
            counts.append(len(posting))
            for doc in posting:
                masks[doc] = masks.get(doc, 0) | (1 << j)
        degree_counts = [self.population - len(masks)] + [0] * len(phrases)
        bins = [[0] * len(phrases) for _ in phrases]
        witnesses = [None] * len(phrases)
        max_degree = [0] * len(phrases)
        for doc, mask in masks.items():
            degree = mask.bit_count()
            degree_counts[degree] += 1
            for j in activated(mask):
                bins[j][degree - 1] += 1
                if degree > max_degree[j]:
                    max_degree[j], witnesses[j] = degree, doc
        return counts, degree_counts, bins, witnesses

    def retained_bytes(self):
        return 0


class BitplaneMemo:
    """Standard exact bitplane counts and bounded canonical-query memoization."""

    def __init__(self, source):
        self.source = source
        self.docs = tuple(sorted(source.population))
        if len(set(self.docs)) != len(self.docs):
            raise ValueError("invalid document population")
        self.positions = {doc: i for i, doc in enumerate(self.docs)}
        self.width = (len(self.docs) + 7) // 8
        self.universe = (1 << len(self.docs)) - 1
        self.keys = {}
        self.sorted_postings = []
        self.masks = []
        self.memo = OrderedDict()

    def observe(self, phrase):
        if phrase not in self.keys:
            packed = bytearray(self.width)
            monotone = True
            last = -1
            values = self.source.postings[phrase]
            for doc in values:
                pos = self.positions[doc]
                byte, offset = divmod(pos, 8)
                bit = 1 << offset
                if packed[byte] & bit:
                    raise ValueError("duplicate posting")
                packed[byte] |= bit
                monotone &= pos > last
                last = pos
            self.keys[phrase] = len(self.masks)
            self.sorted_postings.append(monotone)
            self.masks.append(int.from_bytes(packed, "little"))
        return self.keys[phrase]

    def first(self, ext, slot, phrase):
        if self.sorted_postings[slot]:
            position = one_index(ext)
            return position, self.docs[position]
        for rank, doc in enumerate(self.source.postings[phrase]):
            if (ext >> self.positions[doc]) & 1:
                return rank, doc
        raise ValueError("witness not present")

    def prepare(self, slots):
        planes = []
        union = 0
        for slot in slots:
            carry = bits = self.masks[slot]
            union |= bits
            for i, plane in enumerate(planes):
                if not carry:
                    break
                planes[i] = plane ^ carry
                carry &= plane
            if carry:
                planes.append(carry)
        degrees = [self.universe ^ union]
        for degree in range(1, len(slots) + 1):
            ext = union
            if degree >> len(planes):
                ext = 0
            else:
                for i, plane in enumerate(planes):
                    ext &= plane if (degree >> i) & 1 else self.universe ^ plane
            degrees.append(ext)
        histogram = [region.bit_count() for region in degrees]
        by_slot = {}
        for slot in slots:
            posted = self.masks[slot]
            intersections = [posted & region for region in degrees[1:]]
            bins = [xs.bit_count() for xs in intersections]
            winners = next((xs for xs in reversed(intersections) if xs), 0)
            by_slot[slot] = posted.bit_count(), bins, winners
        return histogram, by_slot

    def answer(self, phrases, slots, compiled):
        histogram, by_slot = compiled
        counts, bins, docs = [], [], []
        for slot in slots:
            count, row, winners = by_slot[slot]
            counts.append(count)
            bins.append(row)
            if not winners:
                docs.append(None)
                continue
            for candidate, phrase in zip(slots, phrases):
                ext = self.masks[candidate] & winners
                if ext:
                    docs.append(self.first(ext, candidate, phrase)[1])
                    break
        return counts, histogram, bins, docs

    def query(self, token, phrases):
        self.source.authorize(token, phrases)
        slots = tuple(self.observe(phrase) for phrase in phrases)
        key = tuple(sorted(slots))
        compiled = self.memo.get(key)
        if compiled is None:
            compiled = self.prepare(key)
            self.memo[key] = compiled
            if len(self.memo) > PLAN_LIMIT:
                self.memo.popitem(last=False)
        else:
            self.memo.move_to_end(key)
        return self.answer(phrases, slots, compiled)

    def retained_bytes(self):
        # Logical packed evidence payload. Python and indexed rank-map overhead
        # are reported separately through the known shared map cardinality.
        return sum((mask.bit_length()+7)//8 for mask in self.masks) + sum(
            (24*len(winners) if isinstance(winners, dict) else (winners.bit_length()+7)//8)
            + 8*(1+len(bins))
            for _, by_slot in self.memo.values()
            for _, bins, winners in by_slot.values()
        ) + sum(8 * (len(keys) + len(hist)) for keys, (hist, _) in self.memo.items())


class LearnedPartition(BitplaneMemo):
    """Learn membership equivalence classes by exact observed splits."""

    def __init__(self, source):
        super().__init__(source)
        self.partition = {0: self.universe} if self.universe else {}
        self.current_atoms = 0
        self.peak_atoms = len(self.partition)
        self.rows = ()
        self.rows_dirty = True
        self.fallback_queries = 0

    def observe(self, phrase):
        unobserved = phrase not in self.keys
        slot = super().observe(phrase)
        if unobserved and self.partition is not None:
            self.rows_dirty = True
            posted = self.masks[slot]
            flag = 1 << slot
            result = {}
            for label, docs in self.partition.items():
                positive = docs & posted
                if positive:
                    result[label | flag] = positive
                if positive != docs:
                    result[label] = docs ^ positive
            self.current_atoms = len(result)
            self.peak_atoms = max(self.peak_atoms, self.current_atoms)
            size = sum((docs.bit_length()+7)//8 for docs in result.values())
            self.partition = result if size <= PARTITION_BYTES and len(result) <= PARTITION_LIMIT else None
            if self.partition is None:
                self.rows = ()
        return slot

    def compute_rows(self):
        self.rows = tuple((label, docs.bit_count(), docs) for label, docs in self.partition.items())
        if sum(row[1] for row in self.rows) != len(self.docs):
            raise ValueError("partition does not cover the declared population")
        self.rows_dirty = False

    def prepare(self, slots):
        if self.partition is None:
            self.fallback_queries += 1
            return super().prepare(slots)
        if self.rows_dirty:
            self.compute_rows()
        query = sum(1 << i for i in slots)
        histogram = [0]*(len(slots)+1)
        buckets = {i: [0]*len(slots) for i in slots}
        best_degree = [0]*len(self.keys)
        winners = [0]*len(self.keys)
        for label, count, docs in self.rows:
            mask = label & query
            degree = mask.bit_count()
            histogram[degree] += count
            for i in activated(mask):
                buckets[i][degree-1] += count
                if degree > best_degree[i]:
                    best_degree[i], winners[i] = degree, docs
                elif degree == best_degree[i]:
                    winners[i] |= docs
        by_slot = {i: (sum(buckets[i]), buckets[i], winners[i]) for i in slots}
        return histogram, by_slot

    def retained_bytes(self):
        return super().retained_bytes() + (
            0 if self.partition is None else
            sum((docs.bit_length()+7)//8 + 8 for docs in self.partition.values()) +
            16 * len(self.rows)
        )


class RepresentativePartition(LearnedPartition):
    """Compile earliest witnesses by atom and term instead of winner bitmaps."""

    def __init__(self,source):
        super().__init__(source)
        self.reps = None

    def observe(self, phrase):
        slot = super().observe(phrase)
        if self.partition is None or self.rows_dirty:
            self.reps = None
        return slot

    def compute_rows(self):
        super().compute_rows()
        names = tuple(self.keys)
        fallback_work = sum(len(self.source.postings[phrase]) for slot, phrase in enumerate(names)
                            if not self.sorted_postings[slot]) * len(self.rows)
        if fallback_work > 262_144:
            self.reps = None
            return
        representations = []
        for label, count, docs in self.rows:
            first = one_index(docs)
            representatives = {
                slot: (first,self.docs[first]) if self.sorted_postings[slot]
                else self.first(docs,slot,names[slot])
                for slot in activated(label)
            }
            representations.append((label,count,representatives))
        self.reps = tuple(representations)

    def prepare(self, slots):
        if self.partition is not None and self.rows_dirty:
            self.compute_rows()
        if self.reps is None:
            self.fallback_queries += 1
            return BitplaneMemo.prepare(self, slots)
        query = sum(1 << i for i in slots)
        histogram = [0]*(len(slots)+1)
        buckets = {i: [0]*len(slots) for i in slots}
        best_degree = [0]*len(self.keys)
        finalists = [[] for _ in self.keys]
        for label, count, reps in self.reps:
            mask = label & query
            degree = mask.bit_count()
            histogram[degree] += count
            for i in activated(mask):
                buckets[i][degree-1] += count
                if degree > best_degree[i]:
                    best_degree[i] = degree
                    finalists[i] = [(mask, reps)]
                elif degree == best_degree[i]:
                    finalists[i].append((mask, reps))
        by_slot = {}
        for i in slots:
            winners = {}
            for mask, reps in finalists[i]:
                for bucket in activated(mask):
                    entry = reps[bucket]
                    if bucket not in winners or entry < winners[bucket]:
                        winners[bucket] = entry
            by_slot[i] = sum(buckets[i]), buckets[i], winners
        return histogram, by_slot

    def answer(self, phrases, slots, compiled):
        histogram, by_slot = compiled
        if not isinstance(by_slot[slots[0]][2], dict):
            return super().answer(phrases, slots, compiled)
        counts, bins, docs = [], [], []
        for slot in slots:
            count, row, winners = by_slot[slot]
            counts.append(count)
            bins.append(row)
            first = next((winners[ordered][1] for ordered in slots if ordered in winners), None)
            docs.append(first)
        return counts, histogram, bins, docs

    def retained_bytes(self):
        return super().retained_bytes() + (
            0 if self.reps is None else sum(16+24*len(reps) for _,_,reps in self.reps)
        )


def validate(report, documents, phrases):
    counts, hist, by_degree, witnesses = report
    assert len(counts) == len(by_degree) == len(witnesses) == phrases
    assert len(hist) == phrases + 1 and sum(hist) == documents
    assert all(sum(row) == count for row, count in zip(by_degree, counts, strict=True))
    assert all(sum(column) == degree * hist[degree]
               for degree, column in enumerate(zip(*by_degree), 1))
    assert all((witness is None) == (count == 0) for count, witness in zip(counts, witnesses))


def exhaustive():
    checked = 0
    docs = (3, 17, 42)
    labels = ("a", "b", "c")
    terms = sum((tuple(permutations(labels, k)) for k in range(1, 4)), ())
    for memberships in product(range(8), repeat=len(docs)):
        raw = {}
        for bit, label in enumerate(labels):
            order = (0, 1, 2) if bit % 2 else (2, 0, 1)
            raw[label] = tuple(docs[i] for i in order if memberships[i] >> bit & 1)
        snapshot = Snapshot(docs, raw)
        engines = [engine(snapshot) for engine in ENGINES]
        for query in terms:
            actual = [engine.query(snapshot.token, query) for engine in engines]
            assert all(actual[0] == value for value in actual[1:]), (memberships, query)
            validate(actual[0], len(docs), len(query))
            checked += 1
        snapshot.current = False
        for engine in engines:
            try:
                engine.query(snapshot.token, labels)
            except PermissionError:
                pass
            else:
                raise AssertionError("stale scope answered a memoized query")
    return checked


ENGINES = (PostingWalk, BitplaneMemo, LearnedPartition, RepresentativePartition)


def synthetic(seed, clustered, docs=8_192, terms=16):
    rng = Random(seed)
    if clustered:
        # Hidden, unrelated realized shapes. They are not supplied to any arm.
        pool = rng.sample(range(1, 1 << terms), 22)
        masks = [rng.choice(pool) if rng.random() > 0.08 else 0 for _ in range(docs)]
    else:
        masks = [rng.getrandbits(terms) for _ in range(docs)]
    # Stress IDs changed between snapshots while retaining nontrivial postings.
    names = sorted(rng.sample(range(1, 10*docs), docs))
    postings = {}
    for bit in range(terms):
        postings[f"t{bit}"] = tuple(doc for doc, mask in zip(names, masks) if (mask >> bit) & 1)
    return Snapshot(names, postings)


def scenarios(source):
    keys = tuple(source.postings)
    rng = Random(8171)
    k = len(keys)
    a = min(8, k)
    subset = lambda index: keys[index:index+a]
    full = keys[:a]
    # No repeated exact ordered complete answers in one-off. Random overlaps
    # and permutation-only reuse are reported separately.
    overlap = [tuple(rng.sample(keys, min(k, rng.randint(3, 7)))) for _ in range(34)]
    combinations_seen = set()
    wide = []
    if k >= 11:
        while len(wide) < 48:
            sample = tuple(rng.sample(keys, rng.randint(8, k - 1)))
            key = tuple(sorted(sample))
            if key not in combinations_seen:
                combinations_seen.add(key)
                wide.append(sample)
    reverse = list(permutations(full, min(4,a)))
    rng.shuffle(reverse)
    return {
        "one_off": [full],
        "overlap": overlap,
        "permutation": reverse[:30],
        "disjoint": [part for i in range(0,k,4) if (part := keys[i:i+4])],
        **({"wide_unseen": wide} if wide else {}),
    }


def exercise(engine, source, plans):
    start_wall, start_cpu = perf_counter_ns(), process_time_ns()
    instance = engine(source)
    results = [instance.query(source.token, query) for query in plans]
    consumed = (perf_counter_ns()-start_wall, process_time_ns()-start_cpu)
    details = {"wall_ns": consumed[0], "cpu_ns": consumed[1],
               "retained_payload_bytes": instance.retained_bytes()}
    if isinstance(instance, LearnedPartition):
        details.update(atoms=instance.current_atoms, peak_atoms=instance.peak_atoms,
                       fallback_plans=instance.fallback_queries,
                       within_cap=instance.partition is not None)
    for result, plan in zip(results, plans, strict=True):
        validate(result, len(source.population), len(plan))
    return results, details


def measure(source, rounds, plan_groups=None):
    results = {}
    shuffle = Random(10391)
    order = tuple(range(len(ENGINES)))
    balanced = [row[i:]+row[:i] for row in (order,tuple(reversed(order))) for i in order]
    for scenario, plans in (plan_groups or scenarios(source)).items():
        samples = []
        expected = None
        for rep in range(rounds):
            if rep % len(balanced) == 0:
                shuffle.shuffle(balanced)
            arms = {}
            for method in balanced[rep % len(balanced)]:
                actual, observation = exercise(ENGINES[method], source, plans)
                if expected is None:
                    expected = actual
                assert actual == expected, (scenario, ARMS[method])
                arms[ARMS[method]] = observation
            samples.append(arms)
        results[scenario] = {"queries": len(plans), "pairs": samples,
            "median": {arm: {metric: median(sample[arm][metric] for sample in samples)
                              for metric in samples[0][arm]} for arm in ARMS}}
    return results


def verify_rebind():
    old = synthetic(19, True, 128, 8)
    shifted = synthetic(27, False, 128, 8)
    q = tuple(old.postings)[:4]
    before = LearnedPartition(old)
    first_result = before.query(old.token, q)
    old.current = False
    fresh = LearnedPartition(shifted)
    for engine, token in ((before, old.token), (fresh, old.token)):
        try:
            engine.query(token, q)
        except PermissionError:
            pass
        else:
            raise AssertionError("old authority accepted after rebind")
    after_result = fresh.query(shifted.token, q)
    assert first_result != after_result == PostingWalk(shifted).query(shifted.token, q)
    return "prior authority refused, fresh recoding exactly re-learned"


def identity(path):
    result = []
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(path) + suffix)
        if candidate.exists():
            info = candidate.stat()
            result.append((suffix, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns))
    return tuple(result)


def observed_pmc(bench, repo, runtime, rounds):
    """Independent integration witness over the prior public corpus fixture."""
    import fcntl

    sys.path.insert(0, str(repo / "apps/desktop/scripts"))
    sys.path.append(str(runtime))
    import data_frequency as worker

    base = json.loads((bench / "frequency-50d-matrix.json").read_text())
    phrases = tuple(base["phrases"])
    extra = ("genome", "cohort", "metabolism", "biopsy", "tissue", "biomarker", "survival", "therapy")
    all_phrases = tuple(dict.fromkeys(phrases + extra))
    path = bench / "worker-50d" / "collection-2.sqlite"

    def plan(names):
        return dict(kind="search", table="*", comparison="frequency",
                    terms=" OR ".join(f'"{name}"' for name in names))

    with (bench / "acquisition.lock").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        before = identity(path)
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN")
            assert db.execute("SELECT stamp FROM snapshot").fetchone()
            docs = db.execute("SELECT id, slot, error FROM docs ORDER BY id").fetchall()
            assert len(docs) == base["documents"] == 17_948
            population = [doc for doc, _, error in docs if error is None]
            files = [(slot, dict(name=f"record-{i}.pdf")) for i, (_,slot,_) in enumerate(docs)]
            names_by_doc = {doc: (slot, info) for (doc,_,_), (slot,info) in zip(docs, files)}
            postings, reading_ns = {}, {}
            for phrase in all_phrases:
                (group,) = worker.parse(plan((phrase,)))
                started = perf_counter_ns()
                postings[phrase] = tuple(worker.identifiers(db, group))
                reading_ns[phrase] = perf_counter_ns() - started
            source = Snapshot(population, postings)
            projected = LearnedPartition(source)
            queries = [phrases, tuple(reversed(phrases)), phrases[:3], (phrases[0], extra[0]),
                       (extra[3], phrases[-1], extra[4])]
            checked = 0
            for query in queries:
                parsed = worker.parse(plan(query))
                expected = dict(warnings=[], citations=[], complete=True)
                worker.distribution(db, path, files, plan(query), expected, 1)
                counts, hist, bins, documents = projected.query(source.token, query)
                assert counts == expected["frequency"]["counts"]
                assert hist == [int(row[1]) for row in expected["rows"]]
                assert bins == expected["frequency"]["byMatches"]
                actual_cites, refs = [], []
                for doc, group in zip(documents, parsed, strict=True):
                    if doc is None:
                        refs.append(None)
                        continue
                    slot, info = names_by_doc[doc]
                    (row,) = db.execute("SELECT rowid FROM terms WHERE terms MATCH ? AND rowid BETWEEN ? AND ? "
                                        "ORDER BY rowid LIMIT 1", (group, doc*worker.STRIDE,
                                                                  (doc+1)*worker.STRIDE-1)).fetchone()
                    cite, _ = worker.cite(db, row, slot, info, worker.TOKEN.findall(group), group)
                    if doc in set(d for d, in db.execute("SELECT doc FROM scan_attempts JOIN docs ON doc=docs.id "
                                                        "WHERE error IS NULL")):
                        cite["ocr"] = True
                    if cite not in actual_cites:
                        actual_cites.append(cite)
                    refs.append(actual_cites.index(cite)+1)
                # Text and passage references are compared only in memory.
                assert actual_cites == expected["citations"] and refs == expected["frequency"]["refs"]
                checked += 1
            counts, hist, bins, _ = projected.query(source.token, phrases)
            assert counts == base["counts"] and hist == base["histogram"] and bins == base["byMatches"]
        assert identity(path) == before

    tasks = scenarios(source)
    tasks["archived_one_off"] = [phrases]
    tasks["archived_permutations"] = list(permutations(phrases))
    tasks["archived_overlaps"] = [phrases, phrases[:3], phrases[1:], (phrases[1], phrases[-1]),
                                  (phrases[0], phrases[2], phrases[-1]), phrases[:2], tuple(reversed(phrases))]
    return {"documents": len(docs), "terms": len(postings), "worker_citation_checks": checked,
            "sqlite": sqlite3.sqlite_version,
            "posting_sql_ns_by_scenario": {name: sum(reading_ns[p] for q in plans for p in set(q))
                                          for name, plans in tasks.items()},
            "one_read_per_term_sql_ns_by_scenario": {name: sum(reading_ns[p] for p in set().union(*plans))
                                                    for name, plans in tasks.items()},
            "query_replay": measure(source, rounds, tasks)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--rounds", type=int, default=8)
    cli.add_argument("--docs", type=int, default=8192)
    cli.add_argument("--bench", type=Path)
    cli.add_argument("--repo", type=Path)
    cli.add_argument("--runtime", type=Path)
    args = cli.parse_args()
    assert args.rounds > 0 and args.docs > 0
    checked = exhaustive()
    ret = {"exact_small_queries": checked, "rebind": verify_rebind(), "real": None, "synthetic": {}}
    for cohort, cluster in (("shared_atoms", True), ("unstructured", False)):
        real = synthetic(3977, cluster, docs=args.docs)
        ret["synthetic"][cohort] = measure(real, args.rounds)
    if args.bench is not None:
        if args.repo is None or args.runtime is None:
            cli.error("--bench requires --repo and --runtime")
        ret["real"] = observed_pmc(args.bench.resolve(), args.repo.resolve(), args.runtime.resolve(), args.rounds)
    print(json.dumps(ret, indent=2))


if __name__ == "__main__":
    main()
