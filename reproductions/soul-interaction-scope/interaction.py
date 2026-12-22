"""Exact tensor-hinge acquisition from trusted 2D SQLite WAL scope."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import random
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter_ns

W, H = 32, 24
SIZE = (W + 1) * (H + 1)
TERM_LIMIT = 64
POINT_LIMIT = 128
SEEDS = (410736, 1908729, 13378101)
RAW = """CREATE TABLE raw(
  x INTEGER CHECK(x BETWEEN 0 AND 32),
  y INTEGER CHECK(y BETWEEN 0 AND 24),
  v INTEGER NOT NULL CHECK(v BETWEEN -17592186044416 AND 17592186044416),
  PRIMARY KEY(x,y)
) STRICT, WITHOUT ROWID"""
COEFF = """CREATE TABLE coeff(
  i INTEGER CHECK(i BETWEEN -1 AND 31),
  j INTEGER CHECK(j BETWEEN -1 AND 23),
  w INTEGER NOT NULL,
  CHECK(i >= 0 OR j >= 0), PRIMARY KEY(i,j)
) STRICT, WITHOUT ROWID"""
STENCIL = """CREATE TABLE stencil(
  c INTEGER, p INTEGER, w INTEGER NOT NULL CHECK(w IN(-2,-1,1)),
  PRIMARY KEY(p,c)
) STRICT, WITHOUT ROWID"""
STATE = """CREATE TABLE profile(
  single INTEGER PRIMARY KEY CHECK(single=1),
  n INTEGER NOT NULL CHECK(n BETWEEN 0 AND 825),
  terms INTEGER NOT NULL CHECK(terms BETWEEN 0 AND 824)
) STRICT"""
SCHEMA_READ = (
    "SELECT type,name,tbl_name,sql FROM sqlite_schema "
    "WHERE name NOT LIKE 'sqlite_%' ORDER BY name"
)
ROOT_READ = "SELECT rootpage FROM sqlite_schema WHERE type='table' AND name='raw'"
PROFILE_READ = 'SELECT n,terms FROM profile WHERE single=1'
TERMS_READ = 'SELECT i,j,w FROM coeff ORDER BY i,j'
STENCIL_READ = 'SELECT p,c,w FROM stencil ORDER BY p,c'
POINT_READ = 'SELECT v FROM raw WHERE x=? AND y=?'
UPSERT = (
    'INSERT INTO raw(x,y,v) VALUES(?,?,?) '
    'ON CONFLICT(x,y) DO UPDATE SET v=excluded.v WHERE raw.v!=excluded.v'
)
DELETE = 'DELETE FROM raw WHERE x=? AND y=?'
DDL = {
    getattr(sqlite3, f'SQLITE_{action}')
    for action in (
        'ALTER_TABLE', 'ATTACH', 'DETACH', 'CREATE_INDEX', 'CREATE_TABLE',
        'CREATE_TEMP_INDEX', 'CREATE_TEMP_TABLE', 'CREATE_TEMP_TRIGGER',
        'CREATE_TEMP_VIEW', 'CREATE_TRIGGER', 'CREATE_VIEW', 'CREATE_VTABLE',
        'DROP_INDEX', 'DROP_TABLE', 'DROP_TEMP_INDEX', 'DROP_TEMP_TABLE',
        'DROP_TEMP_TRIGGER', 'DROP_TEMP_VIEW', 'DROP_TRIGGER', 'DROP_VIEW',
        'DROP_VTABLE', 'ANALYZE', 'REINDEX',
    )
}


def stencil(c):
    if c == 0:
        return ((0, -1), (1, 1))
    return ((c - 1, 1), (c, -2), (c + 1, 1))


STENCIL_VALUES = tuple(sorted((p, c, w) for c in range(max(W, H)) for p, w in stencil(c)))


def local_delta(row, d):
    return f"""
      INSERT INTO coeff(i,j,w)
      SELECT a.c,b.c,{d}*a.w*b.w FROM stencil a CROSS JOIN stencil b
       WHERE a.p={row}.x AND a.c<{W} AND b.p={row}.y AND b.c<{H}
         AND {d}!=0
      ON CONFLICT(i,j) DO UPDATE SET w=w+excluded.w;
      INSERT INTO coeff(i,j,w)
      SELECT a.c,-1,{d}*a.w FROM stencil a
       WHERE a.p={row}.x AND a.c<{W} AND {row}.y=0 AND {d}!=0
      ON CONFLICT(i,j) DO UPDATE SET w=w+excluded.w;
      INSERT INTO coeff(i,j,w)
      SELECT -1,b.c,{d}*b.w FROM stencil b
       WHERE b.p={row}.y AND b.c<{H} AND {row}.x=0 AND {d}!=0
      ON CONFLICT(i,j) DO UPDATE SET w=w+excluded.w;
    """


TRIGGERS = {
    'raw_insert': f"""CREATE TRIGGER raw_insert AFTER INSERT ON raw BEGIN
      UPDATE profile SET n=n+1 WHERE single=1;
      {local_delta('new', '(new.v)')}
    END""",
    'raw_delete': f"""CREATE TRIGGER raw_delete AFTER DELETE ON raw BEGIN
      UPDATE profile SET n=n-1 WHERE single=1;
      {local_delta('old', '(-old.v)')}
    END""",
    'raw_update': f"""CREATE TRIGGER raw_update AFTER UPDATE OF v ON raw BEGIN
      {local_delta('new', '(new.v-old.v)')}
    END""",
    'raw_coordinate': """CREATE TRIGGER raw_coordinate BEFORE UPDATE OF x,y ON raw BEGIN
      SELECT RAISE(ABORT,'coordinate changes need delete and insert');
    END""",
    'term_insert': """CREATE TRIGGER term_insert AFTER INSERT ON coeff BEGIN
      UPDATE profile SET terms=terms+1 WHERE single=1;
    END""",
    'term_delete': """CREATE TRIGGER term_delete AFTER DELETE ON coeff BEGIN
      UPDATE profile SET terms=terms-1 WHERE single=1;
    END""",
    'term_prune': """CREATE TRIGGER term_prune AFTER UPDATE OF w ON coeff
      WHEN new.w=0 BEGIN DELETE FROM coeff WHERE i=new.i AND j=new.j; END""",
}

RAW_TRIGGERS = {'raw_insert', 'raw_delete', 'raw_update'}


def authorizer(operation, name, value, database, source):
    if operation in DDL:
        return sqlite3.SQLITE_DENY
    if operation == sqlite3.SQLITE_PRAGMA and (name.lower(), value) != ('data_version', None):
        return sqlite3.SQLITE_DENY
    if operation in {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE}:
        if database != 'main':
            return sqlite3.SQLITE_DENY
        if name == 'raw' and source is None:
            return sqlite3.SQLITE_OK
        if name == 'coeff' and (source in RAW_TRIGGERS or source == 'term_prune'):
            return sqlite3.SQLITE_OK
        if name == 'profile' and source in {'raw_insert', 'raw_delete', 'term_insert', 'term_delete'}:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def schema(db):
    return tuple(db.execute(SCHEMA_READ))


def bootstrap(db):
    for definition in (RAW, COEFF, STENCIL, STATE):
        db.execute(definition)
    db.executemany('INSERT INTO stencil(p,c,w) VALUES(?,?,?)', STENCIL_VALUES)
    db.execute('INSERT INTO profile VALUES(1,0,0)')
    for definition in TRIGGERS.values():
        db.execute(definition)
    db.commit()


def expected_schema():
    db = sqlite3.connect(':memory:')
    try:
        bootstrap(db)
        return schema(db)
    finally:
        db.close()


def shape(raw):
    """Independent complete recomputation, using repeated finite differences."""
    get = lambda x, y: raw.get((x, y), 0)
    rows = []

    def horizontal(i, y):
        if i == 0:
            return get(1, y) - get(0, y)
        return (get(i + 1, y) - get(i, y)) - (get(i, y) - get(i - 1, y))

    for j in range(H):
        if j == 0:
            w = get(0, 1) - get(0, 0)
        else:
            w = (get(0, j + 1) - get(0, j)) - (get(0, j) - get(0, j - 1))
        if w:
            rows.append((-1, j, w))
    for i in range(W):
        w = horizontal(i, 0)
        if w:
            rows.append((i, -1, w))
        for j in range(H):
            if j == 0:
                d = horizontal(i, 1) - horizontal(i, 0)
            else:
                d = (horizontal(i, j + 1) - horizontal(i, j)) - (horizontal(i, j) - horizontal(i, j - 1))
            if d:
                rows.append((i, j, d))
    return rows


@dataclass(frozen=True)
class Model:
    origin: int
    hor: tuple
    vert: tuple
    cross: tuple

    def value(self, x, y):
        return (
            self.origin
            + sum(w * max(0, x-i) for i, w in self.hor)
            + sum(w * max(0, y-j) for j, w in self.vert)
            + sum(w * max(0, x-i) * max(0, y-j) for i, j, w in self.cross)
        )

    def execute(self, coordinates, work):
        # Compile the acquired interaction for each needed horizontal slice.
        # Its vertical coefficients then combine with the learned y-only law.
        xsites = {i for i, _ in self.hor} | {i for i, _, _ in self.cross}
        ysites = {j for j, _ in self.vert} | {j for _, j, _ in self.cross}
        xs = {x for x, _ in coordinates}
        ys = {y for _, y in coordinates}
        x_rows = {}
        for x in xs:
            x_hinges = {i: max(0, x-i) for i in xsites}
            weights = dict(self.vert)
            for i, j, w in self.cross:
                weights[j] = weights.get(j, 0) + w*x_hinges[i]
            offset = self.origin + sum(w*x_hinges[i] for i,w in self.hor)
            x_rows[x] = (offset, {j: w for j,w in weights.items() if w})
        y_rows = {y: {j: max(0,y-j) for j in ysites} for y in ys}
        work['horizontal_hinge_values'] += len(xs)*len(xsites)
        work['vertical_hinge_values'] += len(ys)*len(ysites)
        work['interaction_slice_term_contributions'] += len(xs)*len(self.cross)
        work['compiled_slice_coefficients'] += sum(len(row) for _, row in x_rows.values())
        work['executed_vertical_terms'] += sum(len(x_rows[x][1]) for x, _ in coordinates)
        return tuple(
            x_rows[x][0] + sum(w*y_rows[y][j] for j,w in x_rows[x][1].items())
            for x,y in coordinates
        )

    @property
    def geometry(self):
        return tuple((i, j) for i, j, _ in self.cross)


def affected(x, y):
    nx = min(W-1, x+1) - max(0, x-1) + 1
    ny = min(H-1, y+1) - max(0, y-1) + 1
    return nx*ny, (nx if y == 0 else 0) + (ny if x == 0 else 0)


class Store:
    def __init__(self, path, create=False):
        start = perf_counter_ns()
        self.path = path
        uri = path.resolve().as_uri() + ('?mode=rwc' if create else '?mode=rw')
        self.db = sqlite3.connect(uri, uri=True, cached_statements=0)
        assert self.db.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('PRAGMA recursive_triggers=ON')
        if create:
            bootstrap(self.db)
        self.identity = self.file_id()
        self.expected = expected_schema()
        self.raw_definition = next(s for s in self.expected if s[1] == 'raw')
        self.db.set_authorizer(authorizer)
        self.work = Counter(setup_ns=perf_counter_ns()-start)
        self.valid = None
        self.history = []
        self.db.set_progress_handler(self.vm, 100)
        self.audit()

    def vm(self):
        self.work['vm_hundred_callbacks'] += 1
        return 0

    def file_id(self):
        stat = self.path.stat()
        return stat.st_dev, stat.st_ino

    def pin(self):
        self.db.execute(ROOT_READ).fetchone()
        self.work['pins'] += 1

    def version(self):
        self.work['version_observations'] += 1
        return self.db.execute('PRAGMA data_version').fetchone()[0]

    def audit(self):
        start = perf_counter_ns()
        self.valid = None
        self.db.execute('BEGIN')
        try:
            self.pin()
            now = self.version()
            self.work['schema_audits'] += 1
            if self.file_id() != self.identity or schema(self.db) != self.expected:
                self.work['rejected_audits'] += 1
                return False
            observed_stencil = tuple(self.db.execute(STENCIL_READ))
            self.work['audit_stencil_rows'] += len(observed_stencil)
            if observed_stencil != STENCIL_VALUES:
                self.work['rejected_audits'] += 1
                return False
            points = {(x, y): v for x, y, v in self.db.execute('SELECT x,y,v FROM raw ORDER BY x,y')}
            stored = list(self.db.execute(TERMS_READ))
            profile = self.db.execute(PROFILE_READ).fetchone()
            self.work['audit_raw_rows'] += len(points)
            self.work['audit_ledger_rows'] += len(stored)
            self.work['audit_coefficient_slots_evaluated'] += W+H+W*H
            if profile != (len(points), len(stored)) or stored != shape(points):
                self.work['rejected_audits'] += 1
                return False
            self.valid = now
            self.work['accepted_audits'] += 1
            return True
        finally:
            self.db.rollback()
            self.work['audit_ns'] += perf_counter_ns()-start

    def write(self, edits):
        start = perf_counter_ns()
        self.db.execute('BEGIN IMMEDIATE')
        prior = self.db.total_changes
        try:
            self.pin()
            if self.version() != self.valid or self.file_id() != self.identity:
                raise RuntimeError('writer requires current scope admission')
            for (x, y), value in edits.items():
                if value is None:
                    changed = self.db.execute(DELETE, (x,y)).rowcount
                else:
                    changed = self.db.execute(UPSERT, (x,y,value)).rowcount
                self.work['raw_mutations'] += changed
                interaction, axes = affected(x,y)
                self.work['interaction_delta_slot_bound'] += changed * interaction
                self.work['axis_delta_slot_bound'] += changed * axes
            self.db.commit()
            self.work['mutating_transactions'] += 1
            self.work['sqlite_total_updated_rows'] += self.db.total_changes - prior
        except Exception:
            self.db.rollback()
            raise
        finally:
            self.work['write_ns'] += perf_counter_ns()-start

    def authority(self, coordinates):
        if self.file_id() != self.identity or self.raw_definition not in schema(self.db):
            self.work['refused_values'] += len(coordinates)
            return (None,) * len(coordinates)
        self.work['raw_point_lookups'] += len(coordinates)
        replies = tuple(self.db.execute(POINT_READ, q).fetchone() for q in coordinates)
        self.work['refused_values'] += sum(row is None for row in replies)
        return tuple(None if row is None else row[0] for row in replies)

    def read(self, coordinates, on_pin=None):
        if not 0 < len(coordinates) <= POINT_LIMIT or any(
            type(x) is not int or type(y) is not int or not 0 <= x <= W or not 0 <= y <= H
            for x, y in coordinates
        ):
            raise ValueError('invalid exact point request')
        start = perf_counter_ns()
        self.db.execute('BEGIN')
        try:
            self.pin()
            if on_pin:
                on_pin()
            if self.version() != self.valid or self.file_id() != self.identity:
                self.valid = None
                return 'unqualified', self.authority(coordinates), None
            profile = self.db.execute(PROFILE_READ).fetchone()
            self.work['profile_rows_read'] += 1
            if profile is None or profile[0] != SIZE or profile[1] > TERM_LIMIT:
                return 'incomplete-or-budgeted', self.authority(coordinates), None
            terms = list(self.db.execute(TERMS_READ))
            self.work['catalog_rows_acquired'] += len(terms)
            origin = self.db.execute(POINT_READ, (0,0)).fetchone()
            self.work['origin_point_lookups'] += 1
            if len(terms) != profile[1] or any(w == 0 for _, _, w in terms) or origin is None:
                self.valid = None
                return 'unqualified', self.authority(coordinates), None
            model = Model(
                origin[0], tuple((i,w) for i,j,w in terms if j == -1),
                tuple((j,w) for i,j,w in terms if i == -1),
                tuple((i,j,w) for i,j,w in terms if i >= 0 and j >= 0),
            )
            expected_prior = set(q for previous in self.history for q in previous)
            self.work['learned_interaction_sites'] += len(model.cross)
            self.work['recognized_interaction_sites'] += sum(q in expected_prior for q in model.geometry)
            self.history = [model.geometry, *[g for g in self.history if g != model.geometry]][:4]
            self.work['inferred_values'] += len(coordinates)
            return 'certified', model.execute(coordinates, self.work), model
        finally:
            self.db.rollback()
            self.work['read_ns'] += perf_counter_ns()-start

    def close(self):
        self.db.close()


def external(path, sql, args):
    start = perf_counter_ns()
    outsider = sqlite3.connect(path)
    try:
        outsider.execute('PRAGMA synchronous=FULL')
        outsider.execute('PRAGMA recursive_triggers=ON')
        with outsider:
            outsider.execute(sql, args)
    finally:
        outsider.close()
    return perf_counter_ns()-start


def storage(path):
    start = perf_counter_ns()
    db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)
    try:
        n = db.execute('PRAGMA page_count').fetchone()[0]
        sz = db.execute('PRAGMA page_size').fetchone()[0]
        try:
            counts = dict(db.execute('SELECT name,sum(pgsize) FROM dbstat GROUP BY name'))
        except sqlite3.OperationalError as unavailable:
            if 'no such table: dbstat' not in str(unavailable):
                raise
            counts = None
    finally:
        db.close()
    per_file = {}
    for suffix in ('','-wal','-shm'):
        file = Path(str(path)+suffix)
        per_file[suffix or 'main'] = file.stat().st_size if file.exists() else 0
    return {'page_count': n, 'page_bytes': sz, 'allocated_table_bytes': counts,
            'file_bytes': per_file, 'inspection_ns': perf_counter_ns()-start}


def checked(store, raw, coordinates, expected, label, tally, on_pin=None):
    before = store.work.copy()
    mode, ys, model = store.read(coordinates, on_pin)
    assert mode == expected and ys == tuple(raw.get(q) for q in coordinates)
    if model is not None:
        truth = shape(raw)
        assert tuple((i,j,w) for i,j,w in truth if i>=0 and j>=0) == model.cross
        assert all(model.value(x,y) == v for (x,y),v in raw.items())
    counts = tally[label]
    counts.update(store.work-before)
    counts.update(requests=1, returned_exact=sum(y is not None for y in ys), **{mode: 1})
    return model


def mutate(store, raw, updates):
    store.write(updates)
    for q, v in updates.items():
        if v is None:
            raw.pop(q)
        else:
            raw[q] = v


def exercise(path, seed, rounds):
    rng = random.Random(seed)
    owner = Store(path, create=True)
    raw = {}
    tally = defaultdict(Counter)
    external_ns = 0
    grid = tuple((x,y) for x in range(W+1) for y in range(H+1))
    additive = {
        (x,y): 73 + 2*x + 3*y - 2*max(0,x-8) + max(0,x-12) + 4*max(0,y-9)
        for x,y in grid
    }
    mutate(owner, raw, additive)
    q = rng.sample(grid,72)
    assert not checked(owner,raw,q,'certified','separable',tally).cross
    interact = { (x,y): v + 2*max(0,x-7)*max(0,y-5) for (x,y),v in raw.items() }
    mutate(owner,raw,interact)
    assert checked(owner,raw,q,'certified','first-product-term',tally).cross == ((7,5,2),)
    for _ in range(rounds):
        p, r = rng.randrange(18,26), rng.randrange(13,19)
        center = p,r
        probes = (*rng.sample(grid,69), center, (16,12), (0,0))
        witnesses = {(0,y) for y in range(H+1)} | {(x,0) for x in range(W+1)} | {(7,5),(8,5),(7,6),(8,6)}
        values = {q:raw[q] for q in witnesses}
        old = { (x,y):raw[x,y] for x in range(p-2,p+3) for y in range(r-3,r+4) }
        extra = {(x,y):v + 7*(3-abs(x-p))*(4-abs(y-r)) for (x,y),v in old.items()}
        mutate(owner,raw,extra)
        assert all(raw[q]==v for q,v in values.items()) and raw[center]-old[center]==84
        found = checked(owner,raw,probes,'certified','hidden-tensor-product',tally)
        assert len(found.cross) == 10
        weights = {(i, j): w for i, j, w in found.cross}
        assert weights[7,5] * weights[p,r] - weights.get((7,r),0) * weights.get((p,5),0) == 56
        tally['hidden-tensor-product']['nonzero_rank_two_minors'] += 1
        mutate(owner,raw,old)
        original = checked(owner,raw,probes,'certified','removed-product',tally)
        assert original.cross == ((7,5,2),)

        missing = raw[16,12]
        mutate(owner,raw,{(16,12):None})
        checked(owner,raw,probes,'incomplete-or-budgeted','point-deleted',tally)
        mutate(owner,raw,{(16,12):missing})
        checked(owner,raw,probes,'certified','point-reinserted',tally)

        changed = raw[0,0]+11
        def arrival():
            nonlocal external_ns
            external_ns += external(path, UPSERT, (0,0,changed))
        checked(owner,raw,probes,'certified','pinned-concurrent-change',tally,arrival)
        raw[0,0] = changed
        checked(owner,raw,probes,'unqualified','foreign-change-authority',tally)
        assert owner.audit()
        changed_shape = checked(owner,raw,probes,'certified','renewed-after-audit',tally)
        assert set(changed_shape.geometry) == {(0,0),(0,1),(1,0),(1,1),(7,5)}
        mutate(owner,raw,{(0,0):73})

    checkerboard = {q:v+((q[0]+q[1])&1) for q,v in raw.items()}
    mutate(owner,raw,checkerboard)
    assert len(shape(raw))>TERM_LIMIT
    checked(owner,raw,q,'incomplete-or-budgeted','term-budget',tally)
    mutate(owner,raw,interact)
    checked(owner,raw,q,'certified','returned-from-budget',tally)
    disk = storage(path)
    ledger = dict(owner.work)
    owner.close()
    owner = Store(path)
    checked(owner,raw,q,'certified','reopened-handle',tally)
    reopen = dict(owner.work)
    owner.close()
    return {'seed':seed,'run':ledger,'reopen':reopen,'outside_writer_wall_ns':external_ns,
            'storage':disk,'cases':tally}


def faults(path):
    own = Store(path, create=True)
    raw = {(x,y):51+2*x+y+3*max(0,x-5)*max(0,y-4) for x in range(W+1) for y in range(H+1)}
    own.write(raw)
    q = ((0,0),(12,14),(19,20),(W,H))
    details = defaultdict(Counter)
    external(path, 'UPDATE coeff SET w=w+1 WHERE i=5 AND j=4', ())
    checked(own,raw,q,'unqualified','damaged-interaction-catalog',details)
    assert not own.audit()
    first = dict(own.work)
    own.close()
    own = Store(path)
    assert own.valid is None
    checked(own,raw,q,'unqualified','reopened-damaged-catalog',details)
    second = dict(own.work)
    own.close()
    return {'cases':details,'first_handle':first,'second_handle':second}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rounds',default=10,type=int)
    args = parser.parse_args()
    with TemporaryDirectory(dir=Path.cwd(),prefix='scratch-') as td:
        folder = Path(td)
        trials = [exercise(folder/f'{seed}.sqlite',seed,args.rounds) for seed in SEEDS]
        rejected = faults(folder/'damaged.sqlite')
    probe = sqlite3.connect(':memory:')
    bootstrap(probe)
    plan = list(probe.execute(
        'EXPLAIN QUERY PLAN SELECT a.c,b.c,a.w*b.w FROM stencil a CROSS JOIN stencil b '
        'WHERE a.p=? AND a.c<32 AND b.p=? AND b.c<24',(7,9)
    ))
    probe.close()
    print(json.dumps({'sqlite':sqlite3.sqlite_version,'delta_query_plan':plan,
                      'traces':trials,'faults':rejected},indent=2))


if __name__ == '__main__':
    main()
