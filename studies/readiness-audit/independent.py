"""Independent exact check of two-state readiness and a label-cost bound."""

from fractions import Fraction as Q
from itertools import product


STATES = tuple(product((0, 1), repeat=2))
BITS = (0, 1)
REWARD = (2, -3)


def least_direct(caps, ready, miss, timely, miss_reward, timely_reward):
    """Enumerate every integral feasible readiness allocation in a small cell."""
    return min(
        sum(
            (cap - early) * miss * miss_reward[first]
            + early * timely * timely_reward[last]
            for (first, last), cap, early in zip(STATES, caps, selection)
        )
        for selection in product(*(range(cap + 1) for cap in caps))
        if sum(selection) == ready
    )


def local_common(caps, ready, miss, timely, miss_reward=REWARD, timely_reward=REWARD):
    """Four deterministic local payoffs, in closed form for an equal reward span."""
    good_good, good_bad, bad_good, bad_bad = caps
    total = sum(caps)
    span = miss_reward[0] - miss_reward[1]
    assert span == timely_reward[0] - timely_reward[1] > 0
    first_value = miss_reward[1] * total + span * (good_good + good_bad)
    if not miss and not timely:
        return 0
    if not miss:
        timely_good = max(0, ready - good_bad - bad_bad)
        return timely_reward[1] * ready + span * timely_good
    if not timely:
        ready_first_good = min(ready, good_good + good_bad)
        return first_value - miss_reward[1] * ready - span * ready_first_good
    most_negative = min(ready, good_bad)
    least_positive = max(0, ready - (total - bad_good))
    return (
        first_value
        + (timely_reward[1] - miss_reward[1]) * ready
        + span * (least_positive - most_negative)
    )


def random_grid_weight(caps, ready, miss, timely, miss_reward, timely_reward):
    """Integrate the deterministic worst values over one shared threshold."""
    cutoffs = sorted({Q(0), miss, timely, Q(1)})
    return sum(
        (stop - start)
        * local_common(caps, ready, miss >= stop, timely >= stop, miss_reward, timely_reward)
        for start, stop in zip(cutoffs, cutoffs[1:])
    )


def check_allocations():
    payoff_pairs = (((2, -3), (2, -3)), ((4, 1), (0, -3)), ((-1, -4), (5, 2)))
    rates = tuple(Q(i, 4) for i in range(5))
    count = 0
    for caps in product(range(3), repeat=4):
        for ready in range(sum(caps) + 1):
            for miss_reward, timely_reward in payoff_pairs:
                for miss, timely in product(rates, repeat=2):
                    exact = least_direct(caps, ready, miss, timely, miss_reward, timely_reward)
                    assert exact == random_grid_weight(
                        caps, ready, miss, timely, miss_reward, timely_reward
                    )
                    count += 1
    return count


def selected_cells():
    hazard = signal = Q(1, 8)
    cells = {}
    for first_raw, last_raw in STATES:
        cell = []
        for first, last in STATES:
            first_likelihood = (1 + signal * (-1) ** (first_raw != first)) / 2
            last_likelihood = (1 + signal * (-1) ** (last_raw != last)) / 2
            step = hazard if first != last else 1 - hazard
            cell.append(Q(1, 2) * step * first_likelihood * last_likelihood)
        cells[first_raw, last_raw] = tuple(cell)
    assert sum(map(sum, cells.values())) == 1
    return cells


def known_law_value(caps, early, fee):
    value = Q(0)
    for first_raw in BITS:
        received = missed = immediate = offered = Q(0)
        for last_raw in BITS:
            cell = caps[first_raw, last_raw]
            emitted = early[first_raw, last_raw]
            assert all(0 <= x <= cap for x, cap in zip(emitted, cell))
            received += max(0, sum(u * REWARD[last] for (_, last), u in zip(STATES, emitted)))
            missed += sum(
                (p - u) * REWARD[first] for (first, _), p, u in zip(STATES, cell, emitted)
            )
            immediate += sum(p * REWARD[first] for (first, _), p in zip(STATES, cell))
            offered += sum(cell)
        value += max(0, immediate, received + max(0, missed) - fee * offered)
    return value


def robust_value(cells, ready, fee):
    value = Q(0)
    for first_raw in BITS:
        row = {b: cells[first_raw, b] for b in BITS}
        immediate = sum(
            cap * REWARD[first] for cell in row.values() for (first, _), cap in zip(STATES, cell)
        )
        offered = sum(map(sum, row.values()))
        buys = []
        for miss in BITS:
            buys.append(
                sum(
                    max(local_common(cell, ready[first_raw, b], miss, timely) for timely in BITS)
                    for b, cell in row.items()
                ) - fee * offered
            )
        value += max(0, immediate, *buys)
    return value


def cycle_witness():
    caps = selected_cells()
    ready = {ab: sum(cell) / 2 for ab, cell in caps.items()}
    baseline = {ab: tuple(p / 2 for p in cell) for ab, cell in caps.items()}
    fee = Q(1, 128)
    assert robust_value(caps, ready, fee) == 0
    assert known_law_value(caps, baseline, fee) == Q(5, 4096)

    cell = caps[0, 0]
    early_total = ready[0, 0]
    good_cap = cell[0] + cell[2]
    bad_cap = cell[1] + cell[3]
    adverse = baseline.copy()
    target = early_total * Q(11, 20)
    adverse[0, 0] = tuple(
        cap * target / good_cap if last == 0 else cap * (early_total - target) / bad_cap
        for (_, last), cap in zip(STATES, cell)
    )
    assert all(sum(adverse[ab]) == ready[ab] for ab in STATES)
    assert known_law_value(caps, adverse, 0) == 0

    target_base = baseline[0, 0][0] + baseline[0, 0][2]
    threshold = (3 * early_total + fee / 2) / 5
    assert (early_total, threshold, target_base) == (Q(259, 2048), Q(314, 4096), Q(315, 4096))
    assert max(0, early_total - bad_cap) <= threshold <= target_base <= min(early_total, good_cap)
    assert 5 * (target_base - threshold) == Q(5, 4096)

    first_good_total = sum(caps[0, b][0] + caps[0, b][1] for b in BITS)
    lower_first_ready = upper_first_ready = Q(0)
    for b in BITS:
        cell = caps[0, b]
        for last in BITS:
            first_good_cap, first_bad_cap = cell[last], cell[2 + last]
            known_ready = (first_good_cap + first_bad_cap) / 2
            lower_first_ready += max(0, known_ready - first_bad_cap)
            upper_first_ready += min(known_ready, first_good_cap)
    missed_total = Q(1, 2) - sum(ready[0, b] for b in BITS)
    assert 5 * (first_good_total - upper_first_ready) - 3 * missed_total == -Q(13, 64)
    assert 5 * (first_good_total - lower_first_ready) - 3 * missed_total == Q(7, 64)
    return threshold / early_total, target_base / early_total


def unequal_span_counterexample():
    fee = Q(1, 8)

    def completion_values(miss, timely):
        return (3 * timely - miss) / 2, (miss - timely) / 2

    assert max(0, *(min(completion_values(Q(m), Q(t))) - fee for m, t in product(BITS, repeat=2))) == 0
    lottery = completion_values(Q(1), Q(1, 2))
    assert lottery == (Q(1, 4), Q(1, 4))
    # (first + 3 * second) / 4 = miss / 4 is a global upper bound on the minimum.
    assert min(lottery) - fee == Q(1, 8)


def log_bounds(x, terms=100):
    if x < 1:
        low, high = log_bounds(1 / x, terms)
        return -high, -low
    t = (x - 1) / (x + 1)
    tail_power = t
    value = Q(0)
    for index in range(terms):
        value += 2 * tail_power / (2 * index + 1)
        tail_power *= t * t
    remainder_bound = 2 * tail_power / ((2 * terms + 1) * (1 - t * t))
    return value, value + remainder_bound


def kl_bounds(p, q):
    good = log_bounds(p / q)
    bad = log_bounds((1 - p) / (1 - q))
    return tuple(p * good[i] + (1 - p) * bad[i] for i in BITS)


def label_count(p0, p1):
    assert (p0, p1) == (Q(314, 518), Q(315, 518))
    decision_lo, decision_hi = kl_bounds(Q(19, 20), Q(1, 20))
    evidence_lo, evidence_hi = kl_bounds(p1, p0)
    assert decision_lo / evidence_hi > 339_300
    assert decision_hi / evidence_lo < 339_301
    return 339_301


if __name__ == "__main__":
    comparisons = check_allocations()
    break_even, profitable = cycle_witness()
    unequal_span_counterexample()
    necessary_labels = label_count(break_even, profitable)
    print(f"{comparisons:,} exact allocation comparisons match the common-threshold payoffs.")
    print("Cycle 80 counts give robust zero; the exact timely aggregate certifies 5/4096.")
    print("Complete timely labels still leave missed payoff in [-13/64, 7/64] after raw first minus.")
    print("Unequal-span control gives randomized value 1/8 versus deterministic zero.")
    print(f"At least {necessary_labels:,} iid targeted labels are needed for both errors at most 5%.")
