"""SOUL retains exact certified tensor slices under trusted transaction deltas."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import importlib.util
import json
from pathlib import Path
import random
import sqlite3
import struct
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

BANK_SLOTS = 8
JOURNAL_SQL = """CREATE TABLE delta_journal(
  i INTEGER NOT NULL CHECK(i BETWEEN -1 AND 31),
  j INTEGER NOT NULL CHECK(j BETWEEN -1 AND 23),
  w INTEGER NOT NULL,
  CHECK(i >= 0 OR j >= 0), PRIMARY KEY(i,j)
) STRICT, WITHOUT ROWID"""


def import_scope(path):
    spec = importlib.util.spec_from_file_location('scope_authority', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def install_extension(scope):
    definitions = {
        'capture_insert': ('AFTER INSERT', 'new', 'new.w'),
        'capture_delete': ('AFTER DELETE', 'old', '-old.w'),
        'capture_update': ('AFTER UPDATE OF w', 'new', 'new.w-old.w'),
    }
    for name, (when, row, value) in definitions.items():
        scope.TRIGGERS[name] = f"""CREATE TRIGGER {name} {when} ON coeff BEGIN
         INSERT INTO delta_journal(i,j,w) VALUES({row}.i,{row}.j,{value})
         ON CONFLICT(i,j) DO UPDATE SET w=w+excluded.w;
        END"""
    original = scope.bootstrap
    original_authorizer = scope.authorizer

    def bootstrap(db):
        db.execute(JOURNAL_SQL)
        original(db)

    def authorizer(action, name, value, database, source):
        if name == 'delta_journal' and database == 'main' and action in {
            sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
        }:
            if source in definitions or (source is None and action == sqlite3.SQLITE_DELETE):
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        return original_authorizer(action,name,value,database,source)

    scope.bootstrap = bootstrap
    scope.authorizer = authorizer


@dataclass(frozen=True, slots=True)
class Slice:
    x: int
    hits: int
    survives: int
    recent: int
    offset: int
    vertical: tuple

    def evaluate(self,y):
        return self.offset + sum(w*max(0,y-j) for j,w in enumerate(self.vertical) if w)


class Bank:
    __slots__ = ("slots","record","storage","demand","stamp")

    def __init__(self,width,height):
        self.slots = BANK_SLOTS
        self.record = struct.Struct(f'<hHHQq{height}q')
        self.storage = bytearray(self.record.size*self.slots)
        self.demand = bytearray(width+1)
        self.stamp = 0
        self.clear()

    def clear(self):
        self.replace([])
        self.demand[:] = b'\x00'*len(self.demand)

    def entries(self):
        records = []
        for slot in range(self.slots):
            x,hits,survives,recent,offset,*vertical = self.record.unpack_from(self.storage,slot*self.record.size)
            if x >= 0:
                records.append(Slice(x,hits,survives,recent,offset,tuple(vertical)))
        return records

    def encoded(self, records):
        block = bytearray(self.record.size*self.slots)
        for slot in range(self.slots):
            struct.pack_into('<h',block,slot*self.record.size,-1)
        for slot, row in enumerate(records):
            self.record.pack_into(block,slot*self.record.size,
                                  row.x,row.hits,row.survives,row.recent,row.offset,*row.vertical)
        return block

    def replace(self, records):
        self.storage = self.encoded(records)

    def prioritize(self,rows):
        winner = sorted(rows,key=lambda row:
                        (row.hits*2+row.survives,row.recent,-row.x),reverse=True)[:self.slots]
        self.replace(winner)
        return {row.x for row in winner}

    @property
    def bytes(self):
        return len(self.storage)+len(self.demand)


def projection(x, origin, changes, height):
    offset = origin
    weights = [0]*height
    active = int(origin != 0)
    for i,j,w in changes:
        if i < 0:
            weights[j] += w
            active += int(w != 0)
        elif x > i:
            quantity = (x-i)*w
            active += int(quantity != 0)
            if j < 0:
                offset += quantity
            else:
                weights[j] += quantity
    return offset, tuple(weights), active


def retained_store(scope):
    class Retained(scope.Store):
        def __init__(self,path,create=False):
            self.bank = Bank(scope.W,scope.H)
            self.owned_write = False
            super().__init__(path,create=create)
            self.db.set_authorizer(self.restrict)

        def restrict(self,action,name,value,database,source):
            if source is None and name in {'raw','delta_journal'} and action in {
                sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
            } and not self.owned_write:
                return sqlite3.SQLITE_DENY
            return scope.authorizer(action,name,value,database,source)

        def forget(self):
            self.work['invalidated_for_scope'] += len(self.bank.entries())
            self.bank.replace([])
            self.bank.demand[:] = b'\x00'*len(self.bank.demand)
            self.bank.stamp = 0

        def audit(self):
            self.forget()
            return super().audit()

        def write(self, edits):
            start = perf_counter_ns()
            self.db.execute('BEGIN IMMEDIATE')
            self.owned_write = True
            initial_writes = self.db.total_changes
            staged_stats = Counter()
            commit_started = False
            try:
                self.pin()
                if self.version() != self.valid or self.file_id() != self.identity:
                    raise RuntimeError('writer requires current scope admission')
                self.work['journal_rows_cleared'] += self.db.execute('DELETE FROM delta_journal').rowcount
                resident = self.bank.entries()
                old = self.db.execute(scope.POINT_READ,(0,0)).fetchone() if resident else None
                self.work['writer_origin_reads'] += int(bool(resident))
                for (x,y), value in edits.items():
                    if value is None:
                        mutated = self.db.execute(scope.DELETE,(x,y)).rowcount
                    else:
                        mutated = self.db.execute(scope.UPSERT,(x,y,value)).rowcount
                    staged_stats['raw_mutations'] += mutated
                    interaction, axes = scope.affected(x,y)
                    staged_stats['interaction_slot_bounds'] += mutated*interaction
                    staged_stats['axis_slot_bounds'] += mutated*axes
                profile = self.db.execute(scope.PROFILE_READ).fetchone()
                self.work['writer_profile_rows'] += 1
                journal = tuple(self.db.execute('SELECT i,j,w FROM delta_journal ORDER BY i,j'))
                delta = tuple(item for item in journal if item[2])
                self.work['journal_rows_observed'] += len(journal)
                self.work['nonzero_net_journal_rows'] += len(delta)
                self.work['cancelled_journal_rows'] += len(journal)-len(delta)
                self.work['peak_journal_rows'] = max(self.work['peak_journal_rows'],len(journal))
                stage = []
                complete = profile is not None and profile[0] == scope.SIZE and profile[1] <= scope.TERM_LIMIT
                if complete and resident:
                    new = self.db.execute(scope.POINT_READ,(0,0)).fetchone()
                    self.work['writer_origin_reads'] += 1
                    assert old is not None and new is not None
                    for row in resident:
                        offset,weights,active = projection(row.x,new[0]-old[0],delta,scope.H)
                        changed_shape = any(weights)
                        changed_offset = offset != 0
                        staged_stats['resident_slice_checks'] += 1
                        staged_stats['delta_terms_projected'] += len(delta)
                        staged_stats['active_projected_contributions'] += active
                        staged_stats['vertical_shapes_preserved'] += not changed_shape
                        staged_stats['offsets_preserved'] += not changed_offset
                        if not changed_offset and not changed_shape:
                            staged_stats['whole_slices_preserved'] += 1
                            staged_stats['projected_cancellation_slices'] += active > 0
                            row = Slice(row.x,row.hits,min(32,row.survives+1),row.recent,row.offset,row.vertical)
                        else:
                            staged_stats['whole_slices_patched'] += 1
                            offset_new = row.offset + offset
                            vertical_new = row.vertical if not changed_shape else tuple(
                                before + change for before,change in zip(row.vertical,weights)
                            )
                            row = Slice(row.x,row.hits,0,row.recent,offset_new,vertical_new)
                        stage.append(row)
                packed = self.bank.encoded(stage)
                self.work['journal_rows_cleared'] += self.db.execute('DELETE FROM delta_journal').rowcount
                commit_started = True
                self.db.commit()
                self.bank.storage = packed
                self.work.update(staged_stats)
                self.work['owned_write_transactions'] += 1
                if not complete:
                    self.work['invalidated_for_scope'] += len(resident)
                    self.bank.demand[:] = b'\x00'*len(self.bank.demand)
                    self.bank.stamp = 0
                return delta
            except Exception:
                self.db.rollback()
                if commit_started:
                    self.valid = None
                    self.forget()
                self.work['rolled_back_transactions'] += 1
                raise
            finally:
                self.owned_write = False
                self.work['owner_sqlite_changed_rows'] += self.db.total_changes-initial_writes
                self.work['write_ns'] += perf_counter_ns()-start

        def read(self,coordinates,on_pin=None):
            if not 0 < len(coordinates) <= scope.POINT_LIMIT or any(
                type(x) is not int or type(y) is not int or not 0 <= x <= scope.W or not 0 <= y <= scope.H
                for x,y in coordinates
            ):
                raise ValueError('invalid exact scope')
            start = perf_counter_ns()
            self.db.execute('BEGIN')
            try:
                self.pin()
                if on_pin is not None:
                    on_pin()
                if self.version() != self.valid or self.file_id() != self.identity:
                    self.valid = None
                    self.forget()
                    return 'unqualified', self.authority(coordinates)
                profile = self.db.execute(scope.PROFILE_READ).fetchone()
                self.work['reader_profile_rows'] += 1
                if profile is None or profile[0] != scope.SIZE or profile[1] > scope.TERM_LIMIT:
                    self.forget()
                    return 'unavailable-shape',self.authority(coordinates)
                resident = {row.x:row for row in self.bank.entries()}
                wanted = Counter(x for x,_ in coordinates)
                missing = set(wanted)-set(resident)
                self.work['demanded_horizontal_slices'] += len(wanted)
                self.work['retained_slice_hits'] += len(wanted)-len(missing)
                self.work['values_from_resident_slices'] += sum(wanted[x] for x in wanted if x in resident)
                self.bank.stamp = min((1 << 64) - 1, self.bank.stamp + 1)
                if self.bank.stamp % 32 == 0:
                    self.bank.demand[:] = bytearray(n//2 for n in self.bank.demand)
                if missing:
                    catalog = tuple(self.db.execute(scope.TERMS_READ))
                    origin = self.db.execute(scope.POINT_READ,(0,0)).fetchone()
                    self.work['reader_catalog_rows'] += len(catalog)
                    self.work['reader_origin_reads'] += 1
                    if len(catalog) != profile[1] or origin is None or any(w==0 for _,_,w in catalog):
                        self.valid = None
                        self.forget()
                        return 'unqualified',self.authority(coordinates)
                    for x in sorted(missing):
                        offset,weights,_ = projection(x,origin[0],catalog,scope.H)
                        resident[x] = Slice(x,0,0,0,offset,weights)
                    self.work['slices_compiled'] += len(missing)
                    self.work['acquisition_terms_projected'] += len(missing)*len(catalog)
                for x, multiplicity in wanted.items():
                    row = resident[x]
                    self.bank.demand[x] = min(32,self.bank.demand[x]+multiplicity)
                    resident[x] = Slice(x,self.bank.demand[x],row.survives,self.bank.stamp,row.offset,row.vertical)
                old_x = {rec.x for rec in self.bank.entries()}
                after = self.bank.prioritize(resident.values())
                self.work['evicted_slices'] += len(old_x-after)
                self.work['admitted_slices'] += len(after-old_x)
                self.work['peak_resident_slots'] = max(self.work['peak_resident_slots'],len(after))
                self.work['vertical_terms_evaluated'] += sum(sum(w != 0 for w in resident[x].vertical)
                                                            for x,_ in coordinates)
                self.work['inferred_values'] += len(coordinates)
                return 'certified',tuple(resident[x].evaluate(y) for x,y in coordinates)
            finally:
                self.db.rollback()
                self.work['read_ns'] += perf_counter_ns()-start
    return Retained


def model(scope,seed):
    return {(x,y):seed+2*x+4*y - 2*max(0,x-8)+4*max(0,y-9)
            +2*max(0,x-7)*max(0,y-5)
            for x in range(scope.W+1) for y in range(scope.H+1)}


def mutate(store,raw,edits,scope):
    before = store.work.copy()
    retained = {row.x:tuple(raw[x,y] for y in range(scope.H+1) if (x,y) in raw)
                for row in store.bank.entries() for x in (row.x,)}
    before_coeff = {(i,j):w for i,j,w in scope.shape(raw)}
    actual_delta = store.write(edits)
    for q,value in edits.items():
        if value is None:
            raw.pop(q)
        else:
            raw[q] = value
    after_coeff = {(i,j):w for i,j,w in scope.shape(raw)}
    expected_delta = tuple(
        (i,j,after_coeff.get((i,j),0)-before_coeff.get((i,j),0))
        for i,j in sorted(before_coeff.keys() | after_coeff.keys())
        if before_coeff.get((i,j),0) != after_coeff.get((i,j),0)
    )
    assert actual_delta == expected_delta
    if len(raw) == scope.SIZE and retained and store.bank.entries():
        preserve = sum(vals == tuple(raw[x,y] for y in range(scope.H+1)) for x,vals in retained.items())
        assert store.work['whole_slices_preserved']-before['whole_slices_preserved'] == preserve
        assert store.work['whole_slices_patched']-before['whole_slices_patched'] == len(retained)-preserve
    check_bank(store,raw,scope)
    return store.work-before


def check_bank(store,raw,scope):
    for row in store.bank.entries():
        assert all(row.evaluate(y)==raw[row.x,y] for y in range(scope.H+1))
    assert len(store.bank.entries()) <= BANK_SLOTS


def checked(store,scope,raw,coordinates,expected,label,tally,on_pin=None):
    before = store.work.copy()
    mode,values = store.read(coordinates,on_pin)
    assert mode == expected and values == tuple(raw.get((x,y)) for x,y in coordinates)
    check_bank(store,raw,scope)
    tally[label].update(store.work-before)
    tally[label].update(requests=1,exact_values=sum(value is not None for value in values),**{mode:1})


def run(scope,retained,path,seed,rounds):
    rng = random.Random(seed)
    owner = retained(path,create=True)
    raw = {}
    counts = defaultdict(Counter)
    writes = defaultdict(Counter)
    external_ns = 0
    selected = (0,4,9,13,19,22,27,31)
    writes['initial'].update(mutate(owner,raw,model(scope,73),scope))
    for _ in range(rounds):
        probes = tuple((x,y) for x in selected for y in rng.sample(range(scope.H+1),8))
        checked(owner,scope,raw,probes,'certified','routine',counts)
        full = tuple((x,y) for x in selected for y in (0,7,14,18,24))
        checked(owner,scope,raw,full,'certified','repeat',counts)

        at_x,at_y = 22,17
        prior = {(x,y):raw[x,y] for x in range(at_x-2,at_x+3) for y in range(at_y-3,at_y+4)}
        changes = {(x,y):value+7*(3-abs(x-at_x))*(4-abs(y-at_y))
                   for (x,y),value in prior.items()}
        assert (at_x,at_y) in changes and changes[at_x,at_y]-prior[at_x,at_y] == 84
        assert all((x,0) not in changes for x in range(scope.W+1))
        assert all((0,y) not in changes for y in range(scope.H+1))
        assert (7,5) not in changes
        impact = mutate(owner,raw,changes,scope)
        assert impact['whole_slices_preserved'] == BANK_SLOTS-1
        assert impact['projected_cancellation_slices'] >= 2
        writes['hidden_bump'].update(impact)
        checked(owner,scope,raw,full,'certified','hidden',counts)
        writes['return_shape'].update(mutate(owner,raw,prior,scope))
        checked(owner,scope,raw,full,'certified','returned',counts)

        old_column = {(13,y):raw[13,y] for y in range(scope.H+1)}
        lift = mutate(owner,raw,{q:value+5 for q,value in old_column.items()},scope)
        assert lift['vertical_shapes_preserved'] == BANK_SLOTS and lift['whole_slices_patched'] == 1
        writes['axis_offset'].update(lift)
        writes['axis_restore'].update(mutate(owner,raw,old_column,scope))

        crowd = tuple((x,rng.randrange(scope.H+1)) for x in range(scope.W+1))
        checked(owner,scope,raw,crowd,'certified','capacity_pressure',counts)
        hole = (19,5)
        missing = raw[hole]
        writes['deleted'].update(mutate(owner,raw,{hole:None},scope))
        checked(owner,scope,raw,(*probes,hole),'unavailable-shape','missing',counts)
        writes['restored'].update(mutate(owner,raw,{hole:missing},scope))
        checked(owner,scope,raw,full,'certified','restored',counts)

        external_value = raw[0,0]+17
        def other_connection():
            nonlocal external_ns
            external_ns += scope.external(path,scope.UPSERT,(0,0,external_value))
        checked(owner,scope,raw,full,'certified','pinned_before_foreign',counts,other_connection)
        raw[0,0] = external_value
        checked(owner,scope,raw,full,'unqualified','foreign',counts)
        assert owner.audit()
        checked(owner,scope,raw,full,'certified','requalified',counts)
        writes['restore_origin'].update(mutate(owner,raw,{(0,0):73},scope))

    occupied = owner.bank.entries()
    initial = raw[4,4]
    try:
        owner.write({(4,4):initial+2,(scope.W+1,4):5})
    except sqlite3.IntegrityError:
        assert owner.bank.entries() == occupied
        checked(owner,scope,raw,full,'certified','rolled_back',counts)
    else:
        raise AssertionError('nonconforming write was committed')

    new_columns = (1,2,3,6,14,21,24,29)
    crowded_shift = tuple((x,y) for x in new_columns for y in range(13))
    evictions_before_shift = owner.work['evicted_slices']
    for _ in range(5):
        checked(owner,scope,raw,crowded_shift,'certified','sustained_shift',counts)
    assert owner.work['evicted_slices'] > evictions_before_shift
    assert {row.x for row in owner.bank.entries()} == set(new_columns)
    checked(owner,scope,raw,crowded_shift,'certified','repeated_shift',counts)
    full = crowded_shift

    other = retained(path.with_name(f'{seed}-isolated.sqlite'),create=True)
    other_raw = {}
    mutate(other,other_raw,model(scope,913),scope)
    assert not other.bank.entries()
    checked(other,scope,other_raw,full,'certified','isolated_first_use',counts)
    checked(owner,scope,raw,full,'certified','original_after_isolation',counts)
    separate = dict(other.work)
    other.close()

    measure = scope.storage(path)
    ledger = dict(owner.work)
    slots = dict(packed_bytes=owner.bank.bytes,object_bytes=(
        sys.getsizeof(owner.bank.storage)+sys.getsizeof(owner.bank.demand)+sys.getsizeof(owner.bank)
        +sys.getsizeof(owner.bank.record)+sys.getsizeof(owner.bank.stamp)
    ),slot_bytes=owner.bank.record.size,slots=BANK_SLOTS)
    owner.close()
    owner=retained(path)
    assert not owner.bank.entries()
    checked(owner,scope,raw,full,'certified','reopen',counts)
    reopen=dict(owner.work)
    owner.close()
    return {'seed':seed,'main':ledger,'separate':separate,'reopen':reopen,'reads':counts,'writes':writes,
            'storage':measure,'persistent_bank':slots,'foreign_writer_ns':external_ns}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope-source',type=Path)
    parser.add_argument('--rounds',default=12,type=int)
    args=parser.parse_args()
    prior = args.scope_source or (Path(__file__).resolve().parents[2] /
            'soul-program-next/public/reproductions/soul-interaction-scope/interaction.py')
    scope=import_scope(prior)
    install_extension(scope)
    retained=retained_store(scope)
    with TemporaryDirectory(dir=Path.cwd(),prefix='scratch-') as td:
        root=Path(td)
        trials=[run(scope,retained,root/f'{seed}.sqlite',seed,args.rounds)
                for seed in (10661437,1983072,46290961)]
    print(json.dumps({'sqlite':sqlite3.sqlite_version,'traces':trials},indent=2))


if __name__=='__main__':
    main()
