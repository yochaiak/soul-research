"""Exact two-world calibration witness, with integer SQLite reconciliation."""

from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
from math import comb
import sqlite3


REBUILD = 120
UPKEEP = 80
FEES = {'A': 17, 'B': 11}
POLICIES = ('cold', 'hold', 'A', 'B', 'AB', 'BA')
LOW = (F(1, 5), F(2, 5))
HIGH = (F(1, 10), F(7, 10))


def law(b_positive):
    """Both worlds have a fair shared cause and aligned positive loading."""
    return {
        (a, b): sum(
            (pa if a else 1 - pa) * (pb if b else 1 - pb) / 2
            for pa, pb in zip((F(1, 4), F(3, 4)), b_positive, strict=True)
        )
        for a, b in product((0, 1), repeat=2)
    }


def outcome(policy, due):
    if policy == 'cold':
        return '', False
    if policy == 'hold':
        return '', True
    observations = ''
    for report in policy:
        positive = due[report == 'B']
        observations += str(positive)
        if positive:
            return observations, True
    return observations, False


def cost(policy, joint):
    total = F(0)
    for due, mass in joint.items():
        observations, upkeep = outcome(policy, due)
        fee = sum(FEES[report] for report in policy[:len(observations)])
        total += mass * (fee + (UPKEEP if upkeep else REBUILD * any(due)))
    return total


def conventional(joint):
    # Enumerate complete conventional policies without assuming a cause model.
    return min(POLICIES, key=lambda policy: cost(policy, joint))


def decisions_after(count, positive_low, positive_high):
    """Both learners and planners receive the same independent observations."""
    low, high = law(LOW), law(HIGH)
    low_cost = {p: cost(p, low) for p in POLICIES}
    high_cost = {p: cost(p, high) for p in POLICIES}
    total = F(0)
    decisions = []
    for successes in range(count + 1):
        p_low = comb(count, successes) * positive_low**successes * (1 - positive_low)**(count-successes) / 2
        p_high = comb(count, successes) * positive_high**successes * (1 - positive_high)**(count-successes) / 2
        joint = {due: p_low * low[due] + p_high * high[due] for due in low}
        policy = conventional(joint)
        decisions.append(policy)
        total += p_low * low_cost[policy] + p_high * high_cost[policy]
    return total, decisions


def replay(connection, policy, opportunity):
    """Acquire evidence, choose a route and answer every requested report."""
    counts = Counter()
    observations = ''
    upkeep = policy == 'hold'
    if policy in ('A', 'B', 'AB', 'BA'):
        for report in policy:
            bit = connection.execute(
                'SELECT demand FROM queue WHERE case_id = ? AND report = ?',
                (opportunity, report),
            ).fetchone()[0]
            counts[report + '_status_reads'] += 1
            observations += str(bit)
            if bit:
                upkeep = True
                break

    amount = None
    if upkeep:
        receipt = connection.execute(
            'SELECT old_total, correction FROM proof WHERE case_id = ? AND current_revision = 2',
            (opportunity,),
        ).fetchone()
        amount = sum(receipt)
        counts['proof_reads'] += 1

    # The eventual requests are delivered after the maintenance decision.
    received = [row[0] for row in connection.execute(
        'SELECT report FROM delivery WHERE case_id = ? ORDER BY report',
        (opportunity,),
    )]
    if received:
        if amount is None:
            amount, rows = connection.execute(
                'SELECT SUM(cents), COUNT(*) FROM ledger WHERE case_id = ?', (opportunity,)
            ).fetchone()
            counts['cold_sums'] += 1
            counts['cold_input_rows'] += rows
        counts['exported_amounts'] += len(received)
    return {report: amount for report in received}, observations, counts


def sqlite_control(world):
    joint = law(world)
    # Couple identical old logs by assigning the unobserved B flags only after
    # laying out the A-positive, first-B-positive, and all-negative cohorts.
    outcomes = []
    for due in ((1, 1), (1, 0), (0, 1), (0, 0)):
        copies = joint[due] * 40
        assert copies.denominator == 1
        outcomes.extend([due] * copies.numerator)
    assert len(outcomes) == 40
    db = sqlite3.connect(':memory:')
    db.executescript('''
        CREATE TABLE queue(case_id INTEGER, report TEXT, demand INTEGER CHECK(demand IN (0, 1)),
          PRIMARY KEY(case_id, report)) STRICT, WITHOUT ROWID;
        CREATE TABLE delivery(case_id INTEGER, report TEXT,
          PRIMARY KEY(case_id, report)) STRICT, WITHOUT ROWID;
        CREATE TABLE ledger(case_id INTEGER, line INTEGER, cents INTEGER,
          PRIMARY KEY(case_id, line)) STRICT, WITHOUT ROWID;
        CREATE TABLE proof(case_id INTEGER PRIMARY KEY, old_total INTEGER,
          current_revision INTEGER, correction INTEGER) STRICT;
    ''')
    expected = {}
    with db:
        for opportunity, due in enumerate(outcomes):
            amounts = [(678 * opportunity + 191 * line) % 2603 - 340 for line in range(120)]
            correction = 13 - 7 * opportunity
            old_total = sum(amounts)
            amounts[opportunity] += correction
            db.executemany('INSERT INTO ledger VALUES (?, ?, ?)',
                           ((opportunity, line, cents) for line, cents in enumerate(amounts)))
            db.executemany('INSERT INTO queue VALUES (?, ?, ?)',
                           ((opportunity, report, demand) for report, demand in zip('AB', due, strict=True)))
            db.executemany('INSERT INTO delivery VALUES (?, ?)',
                           ((opportunity, report) for report, bit in zip('AB', due, strict=True) if bit))
            db.execute('INSERT INTO proof VALUES (?, ?, 2, ?)', (opportunity, old_total, correction))
            expected[opportunity] = {report: sum(amounts)
                                     for report, bit in zip('AB', due, strict=True) if bit}
    assert db.execute('PRAGMA quick_check').fetchone() == ('ok',)

    totals = {}
    transcript = []
    for policy in POLICIES:
        ledger = Counter()
        for opportunity, due in enumerate(outcomes):
            amounts, observations, counts = replay(db, policy, opportunity)
            assert amounts == expected[opportunity]
            assert observations == outcome(policy, due)[0]
            ledger.update(counts)
            if policy == 'AB':
                transcript.append((opportunity, observations, bool(amounts)))
        work = (ledger['A_status_reads'] * FEES['A'] + ledger['B_status_reads'] * FEES['B']
                + ledger['proof_reads'] * UPKEEP + ledger['cold_sums'] * REBUILD)
        assert F(work, 40) == cost(policy, joint)
        totals[policy] = {**ledger, 'modeled_work': str(F(work, 40))}

    # Audit data are available only through a distinct B read on a verified
    # A-positive case. Replay samples the full population as a census control.
    audits = db.execute('''
        SELECT b.demand FROM queue AS a JOIN queue AS b ON a.case_id = b.case_id
        WHERE a.report = 'A' AND a.demand = 1 AND b.report = 'B' ORDER BY a.case_id
    ''').fetchall()
    positive_rate = F(sum(bit for bit, in audits), len(audits))
    # An authorized, complete, linkable delivery ledger can teach the same
    # statistical fact without an additional live status inspection.
    positives_from_delivery, completed_cohort = db.execute('''
        SELECT COUNT(b.report), COUNT(*) FROM queue AS a
        LEFT JOIN delivery AS b ON a.case_id = b.case_id AND b.report = 'B'
        WHERE a.report = 'A' AND a.demand = 1
    ''').fetchone()
    assert F(positives_from_delivery, completed_cohort) == positive_rate
    db.close()
    return transcript, positive_rate, totals


def compare_regret():
    low, high = law(LOW), law(HIGH)
    assert conventional(low) == 'A' and conventional(high) == 'B'
    regrets = {p: (cost(p, low) - cost('A', low), cost(p, high) - cost('B', high))
               for p in POLICIES}
    # Lower bound by averaging the two worlds. Half A and half B attains it.
    assert min((lo + hi) / 2 for lo, hi in regrets.values()) == 1
    assert tuple((a + b) / 2 for a, b in zip(regrets['A'], regrets['B'], strict=True)) == (1, 1)

    # Over the whole fixed-A aligned latent family, the best policy switches
    # from A to B at overlap 9/40. Check the affine regions and their ends.
    lower = law((F(1, 4), F(1, 4)))
    upper = law((F(0), F(1)))
    crossover = law((F(3, 20), F(11, 20)))
    assert crossover[(1, 1)] == F(9, 40)
    for joint, best in ((lower, 'A'), (crossover, 'A'), (crossover, 'B'), (upper, 'B')):
        assert cost(best, joint) == min(cost(p, joint) for p in POLICIES)
        regret = (F(2, 5) * cost('A', joint) + F(3, 5) * cost('B', joint)) - cost(best, joint)
        assert regret <= F(12, 5)
    assert min(F(3, 5) * (cost(p, lower) - cost('A', lower))
               + F(2, 5) * (cost(p, upper) - cost('B', upper)) for p in POLICIES) == F(12, 5)


def main():
    compare_regret()
    transcript_low, overlap_low, low = sqlite_control(LOW)
    transcript_high, overlap_high, high = sqlite_control(HIGH)
    assert transcript_low == transcript_high
    assert (overlap_low, overlap_high) == (F(7, 20), F(11, 20))
    assert Counter(trace for _, trace, _ in transcript_low) == {'1': 20, '01': 5, '00': 15}
    costs = [decisions_after(count, overlap_low, overlap_high) for count in range(9)]
    assert costs[0] == (F(72), ['A']) and costs[1] == (F(359, 5), ['A', 'B'])
    assert (costs[0][0] - costs[1][0]) * 55 == FEES['B']
    assert all(new[0] <= old[0] for old, new in zip(costs, costs[1:]))
    live_probe_cost = (cost('B', law(LOW)) + cost('B', law(HIGH))) / 2
    assert live_probe_cost == costs[0][0]
    assert (cost('B', law(LOW)) - cost('A', law(LOW)),
            cost('B', law(HIGH)) - cost('A', law(HIGH))) == (2, -2)
    next_cost_with_probe, next_policies = decisions_after(1, F(3, 10), F(2, 5))
    assert (next_cost_with_probe, next_policies) == (F(719, 10), ['A', 'B'])
    print(json.dumps({'fixed_log_counts': dict(Counter(trace for _, trace, _ in transcript_low)),
                      'low_world': low, 'high_world': high, 'sqlite_policy_case_runs': 480,
                      'complete_delivery_join_positive_rates': [str(overlap_low), str(overlap_high)],
                      'two_world_minimax_regret': '1', 'aligned_family_minimax_regret': '12/5',
                      'future_cost_by_number_of_audits': [str(pair[0]) for pair in costs],
                      'ordinary_B_probe_prior_average_work': str(live_probe_cost),
                      'next_work_after_ordinary_B_probe': str(next_cost_with_probe),
                      'one_audit_work': 11, 'one_audit_break_even_future_uses': 55},
                     indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
