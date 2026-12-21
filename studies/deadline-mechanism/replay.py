"""Exact finite mechanism certificate, transport negatives, and paired audit counts."""

from collections import Counter
from fractions import Fraction as Q
from itertools import product


SIGNS = (-1, 1)
PAIRS = tuple(product(SIGNS, repeat=2))
TARGET = (-1, -1)
OTHER = (-1, 1)
GOOD = (-1, -1)
BAD = (-1, 1)
FEE = Q(1, 128)
UNIT = Q(1, 8192)


def mechanism_independent():
    """Enumerate the 13 independent uniform source, channel, and readiness bits."""
    caps, ready = Counter(), Counter()
    for first, step, error0, error1, ticket in product(SIGNS, range(8), range(16), range(16), (0, 1)):
        latest = -first if step == 0 else first
        first_raw = first if error0 < 9 else -first
        last_raw = latest if error1 < 9 else -latest
        atom = ((first, latest), (first_raw, last_raw))
        caps[atom] += UNIT
        ready[atom] += UNIT * ticket
    assert sum(caps.values()) == 1
    assert len(caps) == 16 and all(ready[atom] * 2 == value for atom, value in caps.items())
    return caps, ready


def marginal(matrix, axis):
    return {pair: sum(value for atom, value in matrix.items() if atom[axis] == pair) for pair in PAIRS}


def paired_disagreement(before, after):
    """Minimum disagreement across paired tickets with these two joint masses."""
    return sum(abs(before[atom] - after[atom]) for atom in before)


def swap(caps, reference, amount, balance_hidden):
    selected = reference.copy()
    selected[GOOD, TARGET] -= amount
    selected[BAD, TARGET] += amount
    if balance_hidden:
        selected[GOOD, OTHER] += amount
        selected[BAD, OTHER] -= amount
    assert all(0 <= selected[atom] <= capacity for atom, capacity in caps.items())
    return selected


def direct_policy(ready):
    target_selected = marginal(ready, 1)[TARGET]
    latest_good = sum(value for (hidden, raw), value in ready.items() if raw == TARGET and hidden[1] < 0)
    return 5 * latest_good - 3 * target_selected - FEE / 2


def action_payoff(sign):
    return 2 if sign < 0 else -3


def exact_known_law(caps, ready):
    """Enumerate all deterministic gates, including immediate action and abstention."""
    value = 0
    for first_raw in SIGNS:
        cells = {atom: cap for atom, cap in caps.items() if atom[1][0] == first_raw}
        offered = sum(cells.values())
        immediate = sum(cap * action_payoff(hidden[0]) for (hidden, _), cap in cells.items())
        options = [0, immediate]
        for miss, early_minus, early_plus in product((0, 1), repeat=3):
            act_at = {-1: early_minus, 1: early_plus}
            options.append(
                sum(
                    (cap - ready[atom]) * miss * action_payoff(atom[0][0])
                    + ready[atom] * act_at[atom[1][1]] * action_payoff(atom[0][1])
                    for atom, cap in cells.items()
                ) - FEE * offered
            )
        value += max(options)
    return value


def fixed_cell_counts(caps, reference):
    threshold = Q(1, 4096)
    assert direct_policy(reference) == exact_known_law(caps, reference) == 5 * threshold
    target_mass = marginal(caps, 1)[TARGET]
    assert target_mass == Q(259, 1024)
    assert 2 * threshold / target_mass == Q(1, 518)

    one_switch = swap(caps, reference, threshold, balance_hidden=False)
    assert marginal(one_switch, 1) == marginal(reference, 1)
    assert marginal(one_switch, 0) != marginal(reference, 0)
    assert direct_policy(one_switch) == exact_known_law(caps, one_switch) == 0
    assert paired_disagreement(reference, one_switch) == Q(1, 2048)

    double_switch = swap(caps, reference, threshold, balance_hidden=True)
    assert marginal(double_switch, 1) == marginal(reference, 1)
    assert marginal(double_switch, 0) == marginal(reference, 0)
    assert direct_policy(double_switch) == exact_known_law(caps, double_switch) == 0
    assert paired_disagreement(reference, double_switch) == Q(1, 1024)
    assert any(double_switch[atom] * 2 != cap for atom, cap in caps.items())

    for amount in (Q(0), threshold / 2, threshold, threshold * 2):
        for retain_hidden in (False, True):
            after = swap(caps, reference, amount, retain_hidden)
            total = paired_disagreement(reference, after)
            expected_decrease = (Q(5, 4) if retain_hidden else Q(5, 2)) * total
            assert direct_policy(reference) - direct_policy(after) == expected_decrease


def changing_cell_counts(caps, reference):
    shifted = reference.copy()
    # Additional timely negative-payoff mass only, under unchanged unconditional caps.
    delta = Q(5, 12288)
    shifted[BAD, TARGET] += delta
    assert shifted[BAD, TARGET] < caps[BAD, TARGET]
    assert marginal(shifted, 1)[TARGET] - marginal(reference, 1)[TARGET] == delta
    assert paired_disagreement(reference, shifted) == delta
    assert direct_policy(shifted) == 0


def zero_disagreement_counts():
    cases = ((Q(1, 518), 1551), (Q(1, 1024), 3067), (Q(1, 2048), 6134), (Q(5, 12288), 7361))
    for threshold, claimed in cases:
        # Exact rational comparison to 5%, without floating logs.
        p_zero = 1 - threshold
        assert p_zero**claimed <= Q(1, 20) < p_zero**(claimed - 1)


if __name__ == "__main__":
    matrix, reference_ready = mechanism_independent()
    fixed_cell_counts(matrix, reference_ready)
    changing_cell_counts(matrix, reference_ready)
    zero_disagreement_counts()
    print("8,192 finite tapes certify readiness factorization and policy payoff 5/4096.")
    print("A 2-by-2 transport switch preserves both marginals and changes the exact optimum to zero.")
    print("Matched-mass sharp disagreement thresholds: targeted 1/518, global 1/2048, both margins 1/1024.")
    print("With unknown ready-mass drift the sharp global threshold is 5/12288 in this example.")
    print("Zero-disagreement 5% fixed-sample audits: 1,551 targeted; 6,134 global with raw counts;")
    print("3,067 global with both margins; 7,361 global without exact ready-mass agreement.")
