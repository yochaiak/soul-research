"""Exact overlap totals with separately authorized, current marginal evidence."""

from collections import Counter, deque
from dataclasses import dataclass
from itertools import product
import json
import sqlite3


# Departments 0..3, programmes 4..7. Public cost quotes for this fixture only.
QUOTES = {(0, 4): 4096, (0, 5): 80, (0, 6): 12, (1, 4): 24, (1, 5): 17,
          (1, 6): 6, (2, 4): 56, (2, 6): 13, (2, 7): 43, (3, 7): 5000}
VERTICES = frozenset(range(8))
MARGIN = 2  # Declared model charge for a margin read and arithmetic/verification.
INF = 1 + sum(QUOTES.values()) + len(VERTICES) * MARGIN


@dataclass(frozen=True)
class Cut:
    side: tuple
    audits: tuple
    cost: int


def candidate(side, target, visible, eligible):
    side = frozenset(side)
    if not side <= visible or sum(v in side for v in target) != 1:
        return None
    audits = tuple(e for e in QUOTES if e != target and sum(v in side for v in e) == 1)
    if not all(e in eligible for e in audits):
        return None
    return Cut(tuple(sorted(side)), audits, len(side) * MARGIN + sum(QUOTES[e] for e in audits))


def mincut(start, stop, target, visible, eligible):
    # Find an oriented cut side. Each certified current margin on it has a fee.
    # Forbidden reads receive a capacity greater than any admissible cut.
    sink = len(VERTICES)
    residual = [[0] * (sink + 1) for _ in range(sink + 1)]
    for (u, v), cost in QUOTES.items():
        if (u, v) != target:
            residual[u][v] = residual[v][u] = cost if (u, v) in eligible else INF
    for u in VERTICES:
        residual[u][sink] = MARGIN if u in visible else INF
    residual[stop][sink] += INF
    steps = paths = 0
    while True:
        seen = {start: None}
        queue = deque((start,))
        while queue and sink not in seen:
            at = queue.popleft()
            for to, capacity in enumerate(residual[at]):
                steps += 1
                if capacity > 0 and to not in seen:
                    seen[to] = at
                    queue.append(to)
        if sink not in seen:
            return candidate(seen, target, visible, eligible), steps, paths
        u = sink
        path = []
        while u != start:
            parent = seen[u]
            path.append((parent, u))
            u = parent
        taken = min(residual[u][v] for u, v in path)
        for u, v in path:
            residual[u][v] -= taken
            residual[v][u] += taken
        paths += 1


def plan(target, visible, eligible):
    a, b = target
    one, s1, p1 = mincut(a, b, target, visible, eligible)
    two, s2, p2 = mincut(b, a, target, visible, eligible)
    result = min((c for c in (one, two) if c), key=lambda c: c.cost, default=None)
    return result, {'residual_entries_read': s1 + s2, 'augmentations': p1 + p2}


def enumerate_cuts(target, visible, eligible):
    # Independent conventional finite comparator. Enumerate every admissible
    # set of released margin records and account for its actual boundary.
    best = None
    ordered = sorted(visible)
    for mask in range(1 << len(ordered)):
        chosen = {v for bit, v in enumerate(ordered) if mask & (1 << bit)}
        if (target[0] in chosen) == (target[1] in chosen):
            continue
        crossing = [(u, v) for u, v in eligible if (u, v) != target and (u in chosen) != (v in chosen)]
        expected_crossing = sum(1 for u, v in QUOTES if (u, v) != target and (u in chosen) != (v in chosen))
        if len(crossing) != expected_crossing:
            continue
        price = len(chosen) * MARGIN + sum(QUOTES[e] for e in crossing)
        if best is None or price < best:
            best = price
    return best


class ProofRefused(Exception):
    pass


class Ledger:
    def __init__(self):
        self.db = sqlite3.connect(':memory:')
        self.db.executescript('''
            PRAGMA foreign_keys = ON;
            PRAGMA trusted_schema = OFF;
            CREATE TABLE head(fixture TEXT, revision INTEGER, policy_epoch INTEGER, currency TEXT) STRICT;
            INSERT INTO head VALUES ('closed-finance', 1, 1, 'ILS');
            CREATE TABLE support(u INTEGER, v INTEGER, PRIMARY KEY(u, v)) STRICT, WITHOUT ROWID;
            CREATE TABLE margin(scope INTEGER PRIMARY KEY, count INTEGER, cents INTEGER) STRICT;
            CREATE TABLE line(u INTEGER, v INTEGER, entry INTEGER,
                cents INTEGER CHECK(cents BETWEEN -10000000000000000 AND 10000000000000000),
                PRIMARY KEY(u, v, entry), FOREIGN KEY(u, v) REFERENCES support(u, v)) STRICT, WITHOUT ROWID;
            CREATE TRIGGER line_add AFTER INSERT ON line BEGIN
                UPDATE margin SET count = count + 1, cents = cents + NEW.cents WHERE scope IN (NEW.u, NEW.v);
            END;
            CREATE TRIGGER line_del AFTER DELETE ON line BEGIN
                UPDATE margin SET count = count - 1, cents = cents - OLD.cents WHERE scope IN (OLD.u, OLD.v);
            END;
            CREATE TRIGGER fixed_scope BEFORE UPDATE OF u, v ON line BEGIN
                SELECT RAISE(ABORT, 'represent membership changes as delete/insert');
            END;
            CREATE TRIGGER line_change AFTER UPDATE OF cents ON line BEGIN
                UPDATE margin SET cents = cents + NEW.cents - OLD.cents WHERE scope IN (NEW.u, NEW.v);
            END;
        ''')
        self.metrics = Counter()
        self.vm_steps = 0
        self.db.set_progress_handler(self.vm_tick, 1)
        base = self.db.total_changes
        with self.db:
            self.db.executemany('INSERT INTO support VALUES (?,?)', QUOTES)
            self.db.executemany('INSERT INTO margin VALUES (?,0,0)', ((v,) for v in sorted(VERTICES)))
            before = self.db.total_changes
            self.reference = {(u, v, entry): ((u * 37 + v * 61 + entry * 17) % 1201 - 340)
                              for (u, v), count in QUOTES.items() for entry in range(count)}
            # One value cannot be represented exactly as a Float64.
            self.reference[(0, 4, 0)] = 9_007_199_254_740_993
            self.db.executemany('INSERT INTO line VALUES (?,?,?,?)', ((*k, v) for k, v in self.reference.items()))
        self.acquisition = {'source_rows': sum(QUOTES.values()), 'metadata_records': before - base,
                            'extra_maintenance_updates': self.db.total_changes - before - len(self.reference),
                            'sqlite_vm_steps_excluding_ddl': self.vm_steps}

    def vm_tick(self):
        self.vm_steps += 1
        return 0

    def query(self, sql, args=()):
        rows = self.db.execute(sql, args).fetchall()
        self.metrics['sql_statements'] += 1
        self.metrics['returned_rows'] += len(rows)
        self.metrics['returned_json_bytes'] += len(json.dumps(rows, separators=(',', ':')).encode())
        return rows

    def state(self):
        return self.query('SELECT fixture,revision,policy_epoch,currency FROM head')[0]

    def cut_receipts(self, cut, target, visible, eligible, snapshot):
        if candidate(cut.side, target, visible, eligible) != cut:
            raise ProofRefused('wrong cut, missing edge, or unapproved input')
        inside = frozenset(cut.side)
        read = self.query('SELECT scope,count,cents FROM margin WHERE scope IN (' + ','.join('?' * len(inside)) +
                          ') ORDER BY scope', cut.side)
        if tuple(v for v, _, _ in read) != cut.side:
            raise ProofRefused('missing current margin')
        n = sum(c if v < 4 else -c for v, c, x in read)
        total = sum(x if v < 4 else -x for v, c, x in read)
        for u, v in cut.audits:
            c, x = self.sum_cell((u, v))
            direction = 1 if u in inside else -1
            n -= direction * c
            total -= direction * x
        if target[0] not in inside:
            n, total = -n, -total
        if n < 0:
            raise ProofRefused('invalid derived count')
        return (snapshot, target, (n, total))

    def sum_cell(self, edge):
        n, value = self.query('SELECT count(*),coalesce(sum(cents),0) FROM line WHERE u=? AND v=?', edge)[0]
        self.metrics['source_population_summed'] += n
        return n, value

    def answer(self, target, visible, eligible, target_allowed, saved_plan=None, materialized=False):
        self.metrics.clear()
        self.vm_steps = 0
        if not target_allowed:
            raise ProofRefused('target outside authority')
        # Same statement snapshot for margin, cell evidence and postflight.
        self.db.execute('BEGIN')
        self.metrics['transaction_statements'] += 1
        try:
            snapshot = self.state()
            cut, planning = saved_plan if saved_plan else (None, {})
            if materialized:
                amount = self.query('SELECT count,cents FROM scoped_counter WHERE u=? AND v=?', target)
                if len(amount) != 1:
                    raise ProofRefused('ordinary counter unavailable')
                result, mode = (snapshot, target, amount[0]), 'ordinary materialized counter'
            elif cut is not None and cut.cost < QUOTES[target]:
                result = self.cut_receipts(cut, target, visible, eligible, snapshot)
                mode = 'cut'
            else:
                result = (snapshot, target, self.sum_cell(target))
                mode = 'fresh indexed SQL'
            if self.state() != snapshot:
                raise ProofRefused('source or policy changed')
        finally:
            self.db.rollback()
            self.metrics['transaction_statements'] += 1
        self.accept(result, target, target_allowed)
        return result, {'path': mode, **self.metrics, 'sqlite_vm_steps': self.vm_steps}, planning

    def add_ordinary_counter(self, target):
        assert target == (0, 4)
        self.vm_steps = 0
        self.db.executescript('''
            CREATE TABLE scoped_counter(u INTEGER, v INTEGER, count INTEGER, cents INTEGER,
                PRIMARY KEY (u, v)) STRICT, WITHOUT ROWID;
            CREATE TRIGGER target_add AFTER INSERT ON line WHEN NEW.u=0 AND NEW.v=4 BEGIN
                UPDATE scoped_counter SET count=count+1,cents=cents+NEW.cents WHERE u=0 AND v=4;
            END;
            CREATE TRIGGER target_del AFTER DELETE ON line WHEN OLD.u=0 AND OLD.v=4 BEGIN
                UPDATE scoped_counter SET count=count-1,cents=cents-OLD.cents WHERE u=0 AND v=4;
            END;
            CREATE TRIGGER target_edit AFTER UPDATE OF cents ON line WHEN OLD.u=0 AND OLD.v=4 BEGIN
                UPDATE scoped_counter SET cents=cents+NEW.cents-OLD.cents WHERE u=0 AND v=4;
            END;
        ''')
        setup_vm = self.vm_steps
        self.vm_steps = 0
        with self.db:
            self.db.execute('INSERT INTO scoped_counter SELECT ?, ?, count(*), sum(cents) FROM line WHERE u=? AND v=?',
                            (*target, *target))
        activation_vm = self.vm_steps
        retained = self.db.execute('SELECT * FROM scoped_counter').fetchall()
        return {'setup_sqlite_vm_steps': setup_vm, 'late_activation_sqlite_vm_steps': activation_vm,
                'late_activation_source_population_summed': retained[0][2],
                'retained_records': len(retained), 'retained_json_bytes': len(json.dumps(retained, separators=(',', ':')).encode())}

    def grade(self, target):
        amounts = [value for (u, v, _), value in self.reference.items() if (u, v) == target]
        return len(amounts), sum(amounts)

    def revise(self, edit, revised_policy=None, rollback=False):
        before = self.db.total_changes
        self.vm_steps = 0
        reference = dict(self.reference)
        self.db.execute('BEGIN')
        for operation, key, value in edit:
            if operation == 'delete':
                self.db.execute('DELETE FROM line WHERE u=? AND v=? AND entry=?', key)
                del reference[key]
            elif operation == 'insert':
                self.db.execute('INSERT INTO line VALUES (?,?,?,?)', (*key, value))
                reference[key] = value
            elif operation == 'edit':
                self.db.execute('UPDATE line SET cents=? WHERE u=? AND v=? AND entry=?', (value, *key))
                reference[key] = value
            else:
                raise AssertionError(operation)
        self.db.execute('UPDATE head SET revision=revision+1')
        if revised_policy:
            self.db.execute('UPDATE head SET policy_epoch=?', (revised_policy,))
        if rollback:
            self.db.rollback()
        else:
            self.db.commit()
            self.reference = reference
        return {'source_writes': len(edit), 'watermark_writes': 1 + bool(revised_policy),
                'extra_maintenance_updates': self.db.total_changes - before - len(edit) - 1 - bool(revised_policy),
                'rolled_back': rollback, 'sqlite_vm_steps': self.vm_steps}

    def observed(self, visible):
        return self.query('SELECT scope,count,cents FROM margin WHERE scope IN (' + ','.join('?' * len(visible)) +
                          ') ORDER BY scope', tuple(sorted(visible)))

    def accept(self, packet, target, target_allowed):
        if not target_allowed or packet[0] != self.state() or packet[1] != target:
            raise ProofRefused('wrong or out-of-date result')


def refused(call):
    try:
        call()
    except ProofRefused:
        return True
    raise AssertionError('invalid synthetic proof was accepted')


def alternative(ledger, terms):
    # Construct a second authorized history with the same released margins.
    return [('edit', (u, v, 0), ledger.reference[u, v, 0] + sign * 101)
            for u, v, sign in terms]


def run():
    allowed = frozenset(QUOTES)
    checks = 0
    # Enumerate all 256 visibility patterns per target at each of four
    # admissible audit profiles, including asymmetric forbidden boundaries.
    policies = (allowed, frozenset(), frozenset(e for e in allowed if e[0] != 1),
                frozenset(e for e in allowed if e[1] != 4))
    for mask, target, audits in product(range(256), QUOTES, policies):
        visible = frozenset(v for v in VERTICES if mask & (1 << v))
        found, _ = plan(target, visible, audits)
        actual = found.cost if found else None
        assert actual == enumerate_cuts(target, visible, audits)
        checks += 1

    ledger = Ledger()
    conventional = Ledger()
    target = (0, 4)
    bridge = (3, 7)
    index_acquisition = conventional.add_ordinary_counter(target)
    both_hidden = VERTICES - set(target)
    one_hidden_per_side = VERTICES - {0, 3}
    tests = (
        ('dense overlap', target, VERTICES, allowed),
        ('published bridge', bridge, VERTICES, allowed),
        ('bridge with withheld margins', bridge, one_hidden_per_side, allowed),
        ('cheap cell', (1, 6), VERTICES, allowed),
        ('target endpoints withheld', target, both_hidden, allowed),
        ('no approved extra audit', target, VERTICES, frozenset()),
    )
    planned = {name: plan(edge, visible, eligible) for name, edge, visible, eligible in tests}
    rows = []

    def evaluate():
        for name, edge, visible, eligible in tests:
            scoped = planned[name]
            chosen, planning = scoped
            cold, baseline, _ = ledger.answer(edge, visible, eligible, True)
            active, measured, _ = ledger.answer(edge, visible, eligible, True, scoped)
            assert active == cold and active[2] == ledger.grade(edge)
            materialized = None
            if edge == target and name == 'dense overlap':
                ordinary, materialized, _ = conventional.answer(edge, visible, eligible, True, materialized=True)
                assert ordinary == cold
            rows.append({'panel': name, 'revision': active[0][1], 'count': active[2][0],
                         'cents': str(active[2][1]), 'cut': chosen.__dict__ if chosen else None,
                         'planner_acquisition': planning if active[0][1] == 1 else None,
                         'selected': measured, 'direct': baseline, 'conventional_counter': materialized})

    evaluate()
    saved, _, _ = ledger.answer(target, VERTICES, allowed, True, planned['dense overlap'])
    previous_margins = ledger.observed(VERTICES)
    edit1 = [('edit', (0, 4, 0), ledger.reference[0, 4, 0] + 19)]
    edit2 = [('insert', (3, 7, 5000), -701), ('delete', (1, 6, 5), None),
             ('edit', (2, 7, 0), 499)]
    writer = [ledger.revise(edit1, rollback=True)]
    counter_writer = [conventional.revise(edit1, rollback=True)]
    after_rollback, _, _ = ledger.answer(target, VERTICES, allowed, True)
    assert after_rollback == saved and ledger.observed(VERTICES) == previous_margins
    assert conventional.answer(target, VERTICES, allowed, True, materialized=True)[0] == saved
    writer += [ledger.revise(edit1)]
    counter_writer += [conventional.revise(edit1)]
    evaluate()
    writer += [ledger.revise(edit2, revised_policy=2)]
    counter_writer += [conventional.revise(edit2, revised_policy=2)]
    evaluate()

    active, _, _ = ledger.answer(target, VERTICES, allowed, True, planned['dense overlap'])
    ledger.accept(active, target, True)
    assert refused(lambda: ledger.accept(saved, target, True))
    assert refused(lambda: ledger.accept(active, target, False))
    assert refused(lambda: ledger.answer(target, VERTICES, allowed, False))
    assert not ledger.metrics
    cut = planned['dense overlap'][0]
    assert cut and cut.audits
    broken = Cut(cut.side, cut.audits[:-1], cut.cost)
    assert refused(lambda: ledger.answer(target, VERTICES, allowed, True, (broken, {})))
    assert refused(lambda: ledger.answer(target, VERTICES - set(cut.side), allowed, True, (cut, {})))

    # The second world's revisions are released independently. After an
    # internal reassignment along a cycle, all released margins are identical.
    lo = Ledger()
    hi = Ledger()
    lo.revise([])
    hi.revise(alternative(hi, [(0, 4, 1), (0, 5, -1), (1, 5, 1), (1, 4, -1)]))
    assert lo.state() == hi.state() and lo.observed(VERTICES) == hi.observed(VERTICES)
    gap_cycle = hi.grade(target)[1] - lo.grade(target)[1]
    assert gap_cycle == 101
    lo = Ledger()
    hi = Ledger()
    lo.revise([])
    hi.revise(alternative(hi, [(3, 7, 1), (2, 7, -1), (2, 4, 1), (0, 4, -1)]))
    assert lo.state() == hi.state() and lo.observed(one_hidden_per_side) == hi.observed(one_hidden_per_side)
    gap_hidden = hi.grade(bridge)[1] - lo.grade(bridge)[1]
    assert gap_hidden == 101

    # If no margin receipts already exist, actually acquire them together
    # using two ordinary indexed groupings folded into one statement.
    ledger.metrics.clear()
    ledger.vm_steps = 0
    fresh = ledger.query('''SELECT u,count(*),sum(cents) FROM line GROUP BY u
                      UNION ALL SELECT v,count(*),sum(cents) FROM line GROUP BY v''')
    acquire = {**ledger.metrics, 'sqlite_vm_steps': ledger.vm_steps,
               'source_populations_summed': 2 * len(ledger.reference)}
    assert fresh == ledger.observed(VERTICES)
    return {'sqlite_version': sqlite3.sqlite_version, 'exact_plan_comparisons': checks,
            'panels': rows, 'initial_maintenance_acquisition': ledger.acquisition, 'writer': writer,
            'conventional_index_acquisition': index_acquisition, 'conventional_writer_with_margins': counter_writer,
            'fresh_margin_acquisition': acquire,
            'controls': {'indistinguishable_cycle_cents': gap_cycle, 'hidden_margin_bridge_cents': gap_hidden,
                         'rolled_back_unchanged': True, 'stale_revision_refused': True,
                         'revoked_target_refused_before_sql': True,
                         'incomplete_cut_and_revoked_operand_refused': True}}


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, sort_keys=True))
