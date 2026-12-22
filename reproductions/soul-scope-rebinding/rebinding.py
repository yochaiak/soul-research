"""Acquire and recertify sparse tensor projections across current SQLite scopes."""
import argparse
from collections import Counter, OrderedDict, defaultdict
from dataclasses import dataclass
import itertools
import json
from pathlib import Path
import random
import sqlite3
import struct
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

N = 24
SIZE = (N+1)**2
PROBE_LIMIT = 8
POINT_LIMIT = 128
BANK_CAP = 16
PACK = struct.Struct(f'<{N}q')
ORIENTATIONS = tuple(itertools.product((False, True), repeat=3))
SEEDS = (2151079, 7678163, 35741758)


def hinge(x,i):
    return max(0,x-i)


def stencil(i):
    if i == 0:
        return ((0,-1),(1,1))
    return ((i-1,1),(i,-2),(i+1,1))


def lift(i,mirrored):
    if not mirrored:
        return ((i,1),)
    return ((0,-1),(N-i,1)) if i else ((0,-1),)


def reorient(canonical, orientation):
    swap, rev_x, rev_y = orientation
    terms = Counter()
    for (i,j), w in canonical.items():
        if swap:
            i,j = j,i
        for a,ca in lift(i,rev_x):
            for b,cb in lift(j,rev_y):
                terms[a,b] += w*ca*cb
    return dict((site,w) for site,w in terms.items() if w)


def transform_row(terms, mirrored):
    row = Counter()
    for j,w in enumerate(terms):
        if w:
            for i,c in lift(j,mirrored):
                row[i] += c*w
    return tuple(row[j] for j in range(N))


def quote(identifier):
    return '"' + identifier.replace('"','""') + '"'


@dataclass(frozen=True)
class Ranks:
    first: tuple
    second: tuple

    def points(self, i,j):
        return self.first[i], self.second[j]

    def affine(self):
        return all(len(axis) == N+1 and axis[1] > axis[0] and all(
            axis[i] == axis[0]+i*(axis[1]-axis[0]) for i in range(len(axis))
        ) for axis in (self.first,self.second))


class Snapshot:
    def __init__(self,path,counts):
        self.db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,cached_statements=0)
        self.db.execute('PRAGMA query_only=ON')
        self.counts = counts
        self.db.set_progress_handler(self.vm,100)
        self.points = {}
        self.probe_sites = []
        self.db.execute('BEGIN')
        self.db.execute("SELECT rootpage FROM sqlite_schema WHERE type='table' AND name='raw'").fetchone()
        self.counts['read_pins'] += 1
        cols = list(self.db.execute('PRAGMA table_info(raw)'))
        keys = sorted((r for r in cols if r[5]),key=lambda r:r[5])
        value = [r for r in cols if not r[5]]
        assert len(keys)==2 and len(value)==1 and all(r[2]=='INTEGER' for r in cols)
        self.a,self.b = [quote(r[1]) for r in keys]
        self.v = quote(value[0][1])
        self.counts['schema_columns_inspected'] += len(cols)

    def vm(self):
        self.counts['reader_vm_hundred_callbacks'] += 1
        return 0

    def ranks(self):
        first = tuple(x for (x,) in self.db.execute(f'SELECT DISTINCT {self.a} FROM raw ORDER BY {self.a}'))
        second = tuple(y for (y,) in self.db.execute(f'SELECT DISTINCT {self.b} FROM raw ORDER BY {self.b}'))
        size = self.db.execute('SELECT count(*) FROM raw').fetchone()[0]
        self.counts['axis_catalog_values'] += len(first)+len(second)
        self.counts['axis_inspections'] += 2
        self.counts['axis_scan_rows_represented'] += 2*size
        self.counts['density_count_rows_represented'] += size
        layout = Ranks(first,second)
        return layout if size==SIZE and layout.affine() else None

    def raw(self,xy):
        if xy not in self.points:
            self.counts['raw_point_lookups'] += 1
            r = self.db.execute(
                f'SELECT {self.v} FROM raw WHERE {self.a}=? AND {self.b}=?',xy,
            ).fetchone()
            self.points[xy] = r[0] if r is not None else None
        return self.points[xy]

    def mixed(self,ranks,i,j):
        self.counts['current_mixed_site_probes'] += 1
        self.probe_sites.append((i,j))
        weights = tuple((x,y,wx*wy) for x,wx in stencil(i) for y,wy in stencil(j))
        self.counts['mixed_stencil_terms'] += len(weights)
        return sum(w*self.raw(ranks.points(x,y)) for x,y,w in weights)

    def row_value_coefficient(self,ranks,i,j):
        self.counts['projected_site_probes'] += 1
        weights = stencil(j)
        self.counts['projected_stencil_terms'] += 2*len(weights)
        return sum(w*(self.raw(ranks.points(i,v))-self.raw(ranks.points(0,v))) for v,w in weights)

    def row_support(self,ranks,i):
        # This has no access to retained programs. In one pinned raw row and
        # its rank-zero row it independently counts the current nonzero T_y sites.
        a,b,v = self.a,self.b,self.v
        statement = f"""
          WITH row AS (
            SELECT p.{b} AS y, p.{v}-base.{v} AS val
            FROM raw p JOIN raw base ON base.{a}=? AND base.{b}=p.{b}
            WHERE p.{a}=?
          ), differences AS (
            SELECT val, lag(val) OVER (ORDER BY y) AS pre,
             lead(val) OVER (ORDER BY y) AS nxt FROM row
          )
          SELECT count(*),sum(CASE
            WHEN nxt IS NULL THEN 0
            WHEN pre IS NULL THEN (nxt-val != 0)
            ELSE (nxt-val != val-pre) END)
          FROM differences
        """
        actual,n = self.db.execute(statement,(ranks.first[0],ranks.first[i])).fetchone()
        self.counts['projected_support_queries'] += 1
        self.counts['projected_support_joined_pairs'] += actual
        return n if actual==N+1 else None

    def close(self):
        self.db.rollback()
        self.db.close()


class Learner:
    def __init__(self):
        self.tensor = {}
        self.candidates = {}
        self.bank = OrderedDict()
        self.counts = Counter()
        self.latest_path = None
        self.scope_sequence = 0

    def acquire(self,path):
        started = perf_counter_ns()
        source = Snapshot(path,self.counts)
        try:
            ranks = source.ranks()
            assert ranks is not None
            # All source values are read once. The acquired model retains only
            # the finite-difference coefficients and useful dormant projections.
            self.tensor = {(i,j):value for i in range(N) for j in range(N)
                           if (value := source.mixed(ranks,i,j))}
            self.candidates = {o:reorient(self.tensor,o) for o in ORIENTATIONS}
            self.counts['source_coefficients_learned'] = len(self.tensor)
            self.counts['transformed_candidate_terms'] = sum(map(len,self.candidates.values()))
        finally:
            source.close()
            self.counts['source_acquisition_ns'] += perf_counter_ns()-started

    def orientation(self,snapshot,ranks):
        live = list(self.candidates)
        checked = set()
        while len(live)>1 and len(checked)<PROBE_LIMIT:
            positions = set().union(*(self.candidates[o] for o in live))-checked
            best = None
            gain = 0
            for pos in sorted(positions):
                classes = Counter(self.candidates[o].get(pos,0) for o in live)
                distinguished = len(live)**2 - sum(c*c for c in classes.values())
                if distinguished > gain:
                    best,gain = pos,distinguished
                self.counts['candidate_sites_considered'] += 1
            if best is None:
                break
            checked.add(best)
            actual = snapshot.mixed(ranks,*best)
            live = [o for o in live if self.candidates[o].get(best,0)==actual]
        self.counts['orientation_candidates_remaining'] += len(live)
        return live

    def canonical_slice(self,swap,x):
        key = (swap,x)
        if key in self.bank:
            self.bank.move_to_end(key)
            packed,acquired_scope = self.bank[key]
            self.counts['projection_bank_hits'] += 1
            self.counts['earlier_raw_scope_projection_hits'] += acquired_scope != self.scope_sequence
            return PACK.unpack(packed)
        terms = [0]*N
        for (i,j),w in self.tensor.items():
            if swap:
                i,j=j,i
            terms[j] += w*hinge(x,i)
        self.counts['source_tensor_terms_projected'] += len(self.tensor)
        self.counts['new_dormant_projections'] += 1
        self.bank[key] = PACK.pack(*terms),self.scope_sequence
        if len(self.bank)>BANK_CAP:
            self.bank.popitem(last=False)
            self.counts['projection_evictions'] += 1
        return tuple(terms)

    def borrowed_row(self,i,o):
        swap,rx,ry = o
        current_x,source_anchor = (N-i,N) if rx else (i,0)
        selected = self.canonical_slice(swap,current_x)
        base = self.canonical_slice(swap,source_anchor) if source_anchor else (0,)*N
        self.counts['borrowed_row_assemblies'] += 1
        return transform_row(tuple(a-b for a,b in zip(selected,base)),ry)

    def certify(self,snapshot,ranks,i,what):
        present = tuple((j,w) for j,w in enumerate(what) if w)
        n = snapshot.row_support(ranks,i)
        if n != len(present):
            self.counts['row_cardinality_refusals'] += 1
            return False
        for j,w in present:
            if snapshot.row_value_coefficient(ranks,i,j) != w:
                self.counts['row_coefficient_refusals'] += 1
                return False
        return True

    def answer(self,path,raw_queries,on_pin=None):
        if not 0 < len(raw_queries) <= POINT_LIMIT:
            raise ValueError('exact query count outside scope')
        started = perf_counter_ns()
        if path != self.latest_path:
            self.scope_sequence += 1
            self.latest_path = path
        snapshot = Snapshot(path,self.counts)
        orientation = []
        certified = set()
        try:
            if on_pin is not None:
                on_pin()
            ranks = snapshot.ranks()
            if ranks is None:
                self.counts['inadmissible_raw_layouts'] += 1
            else:
                orientation = self.orientation(snapshot,ranks)
            compiled = {}
            if orientation:
                xr = {u:i for i,u in enumerate(ranks.first)}
                yr = {v:j for j,v in enumerate(ranks.second)}
                for u in sorted({u for u,_ in raw_queries if u in xr}):
                    i = xr[u]
                    options = {self.borrowed_row(i,o) for o in orientation}
                    if len(options)==1:
                        expected = options.pop()
                        if self.certify(snapshot,ranks,i,expected):
                            compiled[u] = expected
                            certified.add(i)
                    else:
                        self.counts['ambiguous_row_programs'] += 1
            values = []
            for u,v in raw_queries:
                if u in compiled and v in yr:
                    j = yr[v]
                    # Neither source axis values nor old target answers are used.
                    ambient = snapshot.raw((u,ranks.second[0])) + snapshot.raw((ranks.first[0],v))
                    ambient -= snapshot.raw((ranks.first[0],ranks.second[0]))
                    values.append(ambient + sum(w*hinge(j,k) for k,w in enumerate(compiled[u]) if w))
                    self.counts['vertical_hinge_terms_executed'] += sum(w != 0 for w in compiled[u])
                    self.counts['certified_outputs'] += 1
                else:
                    values.append(snapshot.raw((u,v)))
                    self.counts['authority_outputs_requested'] += 1
            self.counts['absent_outputs'] += sum(v is None for v in values)
            self.counts['certified_projected_rows'] += len(certified)
            self.counts['requests'] += 1
            proof = {xr[u]: weights for u,weights in compiled.items()}
            return tuple(values),orientation,certified,tuple(snapshot.probe_sites),proof
        finally:
            snapshot.close()
            self.counts['reader_ns'] += perf_counter_ns()-started


def facts(p,o):
    i,j=p
    swap,rx,ry=o
    i=N-i if rx else i
    j=N-j if ry else j
    return (j,i) if swap else (i,j)


def canonical(x,y):
    return (9+4*x-y+3*hinge(x,6)-2*hinge(y,10)
            +2*x*y-3*hinge(x,3)*hinge(y,7)+4*hinge(x,11)*hinge(y,5)
            +hinge(x,15)*hinge(y,17))


def terrain(o,shift):
    return {(i,j):canonical(*facts((i,j),o))+shift+(2+shift%11)*hinge(i,3+shift%12)
            -(1+shift%7)*hinge(j,7+shift%10)+i-3*j
            for i in range(N+1) for j in range(N+1)}


class Writer:
    def __init__(self,path,rng,raw,irregular=False):
        start=perf_counter_ns()
        self.path=path
        self.db=sqlite3.connect(path)
        assert self.db.execute('PRAGMA journal_mode=WAL').fetchone()[0]=='wal'
        self.db.execute('PRAGMA synchronous=FULL')
        self.work=Counter()
        def progress():
            self.work['writer_vm_hundred_callbacks'] += 1
            return 0
        self.db.set_progress_handler(progress,100)
        cols=[quote(f'c_{identifier}') for identifier in rng.sample(range(1_000_000),3)]
        self.a,self.b,self.v=cols
        xa,ya=rng.randrange(-5000,5000),rng.randrange(-5000,5000)
        dx,dy=rng.randrange(3,19),rng.randrange(3,19)
        self.ranks=Ranks(tuple(xa+dx*i+int(irregular and i==N//2) for i in range(N+1)),
                         tuple(ya+dy*i for i in range(N+1)))
        self.db.execute(f"""CREATE TABLE raw({self.a} INTEGER,{self.b} INTEGER,
            {self.v} INTEGER NOT NULL CHECK({self.v} BETWEEN -8796093022208 AND 8796093022208),
            PRIMARY KEY({self.a},{self.b})) STRICT, WITHOUT ROWID""")
        self.db.executemany('INSERT INTO raw VALUES(?,?,?)',
                            ((*self.ranks.points(i,j),y) for (i,j),y in raw.items()))
        self.db.commit()
        self.work['inserted_raw_rows'] += len(raw)
        self.work['creator_wall_ns'] += perf_counter_ns()-start

    def changed(self,rank,value):
        start=perf_counter_ns()
        with self.db:
            self.db.execute(
                f'UPDATE raw SET {self.v}=? WHERE {self.a}=? AND {self.b}=?',
                (value,*self.ranks.points(*rank)),
            )
        self.work['in_flight_raw_writes'] += 1
        self.work['in_flight_writer_ns'] += perf_counter_ns()-start

    def storage(self):
        t=perf_counter_ns()
        pages=self.db.execute('PRAGMA page_count').fetchone()[0]
        pgbytes=self.db.execute('PRAGMA page_size').fetchone()[0]
        found={}
        for suffix in ('','-wal','-shm'):
            file=Path(str(self.path)+suffix)
            found[suffix or 'main']=file.stat().st_size if file.exists() else 0
        return dict(page_count=pages,page_bytes=pgbytes,file_bytes=found,inspection_ns=perf_counter_ns()-t)

    def close(self):
        self.db.close()


def structural_size(*roots):
    """Logical CPython allocation footprint with internally shared objects counted once."""
    seen=set()
    def visit(item):
        if id(item) in seen:
            return 0
        seen.add(id(item))
        own=sys.getsizeof(item)
        if isinstance(item,dict):
            return own+sum(visit(k)+visit(v) for k,v in item.items())
        if isinstance(item,(tuple,list)):
            return own+sum(map(visit,item))
        return own
    return sum(map(visit,roots))


def exercise(folder,seed,rounds):
    rng=random.Random(seed)
    learner=Learner()
    scope=Writer(folder/'source.sqlite',rng,terrain((0,0,0),0))
    learner.acquire(scope.path)
    writers=Counter(scope.work)
    observations=[scope.storage()]
    scope.close()
    cases=defaultdict(Counter)
    serial=0
    last_probes=()

    def checked(label,scope,truth,queries,expected=None,callback=None):
        nonlocal last_probes
        before=learner.counts.copy()
        result,live,admitted,last_probes,proof=learner.answer(scope.path,tuple(scope.ranks.points(*q) for q in queries),callback)
        assert result==tuple(truth.get(q) for q in queries)
        for x,weights in proof.items():
            assert all(sum(w*hinge(y,j) for j,w in enumerate(weights)) ==
                       truth[x,y]-truth[x,0]-truth[0,y]+truth[0,0] for y in range(N+1))
        if expected is not None:
            assert live==[expected], (label,live,expected)
        cases[label].update(learner.counts-before)
        cases[label]['exact_available'] += sum(v is not None for v in result)
        return admitted

    def make(raw,irregular=False):
        nonlocal serial
        serial+=1
        return Writer(folder/f'target-{serial}.sqlite',rng,raw,irregular)

    def release(writer):
        writers.update(writer.work)
        observations.append(writer.storage())
        writer.close()

    ordinary=tuple(itertools.product((2,6,9,12,17,22),(0,4,9,13,17,24)))
    candidates=set().union(*learner.candidates.values())
    p,r=next((p,r) for p in range(9,17) for r in range(8,17)
             if not candidates.intersection(itertools.product((p-3,p,p+3),(r-3,r,r+3))))
    for _ in range(rounds):
        shuffled=list(ORIENTATIONS)
        rng.shuffle(shuffled)
        for o in shuffled:
            physical=terrain(o,rng.randrange(-1400,1400))
            target=make(physical)
            admitted=checked('affine-rebound',target,physical,ordinary,o)
            assert admitted=={x for x,_ in ordinary}
            release(target)

        o=rng.choice(ORIENTATIONS)
        stable=terrain(o,rng.randrange(-1400,1400))
        bumped={(x,y):v+6*max(0,3-abs(x-p))*max(0,3-abs(y-r)) for (x,y),v in stable.items()}
        assert bumped[p,r]-stable[p,r]==54
        query=tuple(itertools.product((p-4,p,p+4),(0,r-3,r,r+3,N)))
        target=make(bumped)
        allowed=checked('hidden-new-interaction',target,bumped,query,o)
        assert allowed=={p-4,p+4}
        cases['hidden-new-interaction']['undetected_by_orientation_probes']+=1
        release(target)
        target=make(stable)
        assert checked('return',target,stable,query,o)=={p-4,p,p+4}
        release(target)

        # Alter an existing coefficient outside the distinguishing stencil sites.
        # The projected support remains identical on the affected queried row.
        candidate = learner.candidates[o]
        i,j,existing = next((i,j,existing)
            for i,j in sorted(candidate) if (i,j) not in last_probes
            if (existing := sum(w*hinge(N,k) for (k,t),w in candidate.items() if t==j)))
        signed = 2 if existing > 0 else -2
        altered = {(x,y):v+signed*hinge(x,i)*hinge(y,j) for (x,y),v in stable.items()}
        same_support_queries = ((i,0),(i,j+1),(i,N),(N,0),(N,j+1),(N,N))
        target=make(altered)
        assert checked('same-support-changed-coefficient',target,altered,same_support_queries,o)=={i}
        release(target)

        target=make(stable)
        changed=dict(stable)
        changed[p,r]+=91
        assert checked('pinned-writer-commit',target,stable,query,o,
                       lambda:target.changed((p,r),changed[p,r]))=={p-4,p,p+4}
        assert checked('read-after-commit',target,changed,query,o)=={p-4,p+4}
        release(target)

    o=ORIENTATIONS[5]
    reference=terrain(o,113)
    irregular=make(reference,True)
    assert not checked('irregular-raw-axis',irregular,reference,ordinary)
    release(irregular)
    missing=dict(reference)
    missing.pop((12,9))
    incomplete=make(missing)
    assert not checked('missing-raw-point',incomplete,missing,ordinary)
    release(incomplete)
    additive={(i,j):71+4*i-2*j+hinge(i,9) for i,j in reference}
    unrelated=make(additive)
    assert len(checked('unsupported-law',unrelated,additive,ordinary)) < len({x for x,_ in ordinary})
    release(unrelated)
    return dict(seed=seed,scopes=serial+1,learner=learner.counts,cases=cases,writers=writers,
                projection_bytes=PACK.size*len(learner.bank),
                learned_structures_bytes=structural_size(learner.tensor,learner.candidates,learner.bank),
                projection_container_bytes=structural_size(learner.bank),
                peak_scope_storage=dict(
                    maximum_pages=max(e['page_count'] for e in observations),
                    page_bytes=observations[0]['page_bytes'],
                    files={f:max(e['file_bytes'][f] for e in observations) for f in observations[0]['file_bytes']},
                    storage_probe_ns=sum(e['inspection_ns'] for e in observations),
                ))


def symmetric_scope(folder):
    rng=random.Random(115831)
    square={(x,y):abs(x-N//2)*abs(y-N//2)+5*x-y
            for x in range(N+1) for y in range(N+1)}
    source=Writer(folder/'sym-source.sqlite',rng,square)
    rebound={(x,y):square[facts((x,y),(True,True,False))]+2*x-7*y+114
             for x,y in square}
    target=Writer(folder/'sym-target.sqlite',rng,rebound)
    learner=Learner()
    learner.acquire(source.path)
    assert len({tuple(sorted(s.items())) for s in learner.candidates.values()})==1
    queries=tuple(itertools.product((0,3,9,13,21,N),(0,7,10,15,18,N)))
    values,mappings,rows,probes,proof=learner.answer(target.path,tuple(target.ranks.points(*q) for q in queries))
    assert len(mappings)==8 and not probes and rows=={x for x,_ in queries}
    assert values==tuple(rebound[q] for q in queries)
    for x,weights in proof.items():
        assert all(sum(w*hinge(y,j) for j,w in enumerate(weights)) ==
                   rebound[x,y]-rebound[x,0]-rebound[0,y]+rebound[0,0] for y in range(N+1))
    result=dict(source=source.work,target=target.work,learner=learner.counts,
                source_storage=source.storage(),target_storage=target.storage(),
                surviving_correspondences=len(mappings),exact_available=len(values))
    source.close()
    target.close()
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rounds',default=3,type=int)
    args=p.parse_args()
    with TemporaryDirectory(dir=Path.cwd(),prefix='scratch-') as td:
        traces=[]
        for seed in SEEDS:
            folder=Path(td)/str(seed)
            folder.mkdir()
            traces.append(exercise(folder,seed,args.rounds))
        symmetric=symmetric_scope(Path(td))
    print(json.dumps({'sqlite':sqlite3.sqlite_version,'traces':traces,'symmetry':symmetric,
                      'projection_capacity':BANK_CAP,
                      'packed_projection_capacity_bytes':BANK_CAP*PACK.size},indent=2))


if __name__=='__main__':
    main()
