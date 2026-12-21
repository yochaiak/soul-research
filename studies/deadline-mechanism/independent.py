"""Exact independent replay of the readiness transport and paired audit."""

from fractions import Fraction as F

PAIRS = ((-1, -1), (-1, 1), (1, -1), (1, 1))
PRICE = F(1, 128)
TARGET = 0
ALTERNATE = 1
GOOD_ROW = 0
BAD_ROW = 1
CHANGE = F(1, 4096)


def caps():
    # The hidden pair has mass 7/16 on each diagonal entry and 1/16 on each
    # off-diagonal. Each channel uses numerators 9 (match) and 7 (flip) over 16.
    return tuple(
        tuple(
            F(
                (7 if first == second else 1)
                * (9 if first == raw_first else 7)
                * (9 if second == raw_second else 7),
                4096,
            )
            for raw_first, raw_second in PAIRS
        )
        for first, second in PAIRS
    )


def row_totals(table):
    return tuple(map(sum, table))


def column_totals(table):
    return tuple(map(sum, zip(*table)))


def marginal_readiness(capacity, selected):
    for summarize in (row_totals, column_totals):
        assert tuple(2 * value for value in summarize(selected)) == summarize(capacity)


def target_payoff(selected):
    gain = sum(
        row[TARGET] * (2 if hidden[1] < 0 else -3)
        for hidden, row in zip(PAIRS, selected)
    )
    return gain - PRICE / 2


def optimal_payoff(capacity, selected):
    result = F(0)
    for columns in ((0, 1), (2, 3)):
        immediate = F(0)
        miss = F(0)
        timely = [F(0), F(0)]
        offered = F(0)
        for hidden, mass, ready in zip(PAIRS, capacity, selected):
            first_reward = 2 if hidden[0] < 0 else -3
            later_reward = 2 if hidden[1] < 0 else -3
            for index, column in enumerate(columns):
                offered += mass[column]
                immediate += mass[column] * first_reward
                miss += (mass[column] - ready[column]) * first_reward
                timely[index] += ready[column] * later_reward
        after_buy = sum(max(0, reward) for reward in (*timely, miss)) - PRICE * offered
        result += max(0, immediate, after_buy)
    return result


def change(reference, drops, gains, compensate=False):
    after = [list(row) for row in reference]
    after[GOOD_ROW][TARGET] -= drops
    after[BAD_ROW][TARGET] += gains
    if compensate:
        after[GOOD_ROW][ALTERNATE] += drops
        after[BAD_ROW][ALTERNATE] -= gains
    return tuple(map(tuple, after))


def feasible(capacity, selected):
    assert all(
        0 <= ready <= mass
        for cap_row, ready_row in zip(capacity, selected)
        for mass, ready in zip(cap_row, ready_row)
    )


def nested_disagreement(before, after):
    # Matching as much as possible within each hidden/raw atom realizes
    # this minimum. A changed cell forces at least its change in mass.
    return sum(
        abs(original - changed)
        for row_before, row_after in zip(before, after)
        for original, changed in zip(row_before, row_after)
    )


def minimum_zero_count(threshold):
    denominator = threshold.denominator
    numerator = denominator - threshold.numerator

    def enough(samples):
        return 20 * pow(numerator, samples) <= pow(denominator, samples)

    upper = 1
    while not enough(upper):
        upper *= 2
    lower = 0
    while upper - lower > 1:
        mid = (lower + upper) // 2
        if enough(mid):
            upper = mid
        else:
            lower = mid
    assert not enough(upper - 1) and enough(upper)
    return upper


def run():
    capacity = caps()
    assert sum(row_totals(capacity)) == 1
    reference = tuple(tuple(value / 2 for value in row) for row in capacity)
    assert target_payoff(reference) == optimal_payoff(capacity, reference) == F(5, 4096)
    assert column_totals(capacity)[TARGET] == F(259, 1024)

    two_margins = change(reference, CHANGE, CHANGE, compensate=True)
    marginal_readiness(capacity, two_margins)
    feasible(capacity, two_margins)
    assert target_payoff(two_margins) == optimal_payoff(capacity, two_margins) == 0
    assert nested_disagreement(reference, two_margins) == F(1, 1024)

    raw_margin = change(reference, CHANGE, CHANGE)
    assert column_totals(raw_margin) == column_totals(reference)
    assert row_totals(raw_margin) != row_totals(reference)
    feasible(capacity, raw_margin)
    assert target_payoff(raw_margin) == 0
    assert nested_disagreement(reference, raw_margin) == F(1, 2048)
    assert nested_disagreement(reference, raw_margin) / column_totals(capacity)[TARGET] == F(1, 518)

    unmatched = change(reference, F(0), F(5, 12288))
    feasible(capacity, unmatched)
    assert target_payoff(unmatched) == 0
    assert nested_disagreement(reference, unmatched) == F(5, 12288)

    # An intermediate positive drift bound gives a threshold between unknown
    # drift and exact matching. This witness attains the boundary.
    partial = change(reference, F(1, 10240), F(7, 20480))
    feasible(capacity, partial)
    assert column_totals(partial)[TARGET] - column_totals(reference)[TARGET] == F(1, 4096)
    assert target_payoff(partial) == 0
    assert nested_disagreement(reference, partial) == F(9, 20480)

    thresholds = [F(1, 518), F(1, 2048), F(1, 1024), F(5, 12288), F(9, 20480)]
    counts = [minimum_zero_count(p) for p in thresholds]
    assert counts[:4] == [1551, 6134, 3067, 7361]

    # The audit regime is sampled independently of the source tapes. Every
    # episode has the break-even mixture law, and audits share the same regime.
    shifted = change(reference, 2 * CHANGE, 2 * CHANGE, compensate=True)
    feasible(capacity, shifted)
    marginal_readiness(capacity, shifted)
    mixture = tuple(
        tuple((a + b) / 2 for a, b in zip(left, right))
        for left, right in zip(reference, shifted)
    )
    assert mixture == two_margins
    assert nested_disagreement(reference, shifted) == F(1, 512)
    samples = counts[2]
    independent_zero = (1 - F(1, 1024)) ** samples
    regime_zero = F(1, 2) + F(1, 2) * (1 - F(1, 512)) ** samples
    assert independent_zero <= F(1, 20)
    assert regime_zero > F(1, 2)
    assert F(1, 2) * F(1, 512) == F(1, 1024)

    print("The cap table gives exact optimal values 5/4096 and zero with both margins fixed.")
    print("All four original mismatch thresholds have feasible break-even witnesses.")
    print("Minimum iid zero-mismatch counts:", ", ".join(map(str, counts[:4])) + ".")
    print(f"With drift at most 1/4096, the sharp threshold is 9/20480 and the iid count is {counts[4]}.")
    print(f"A shared regime leaves zero-mismatch probability above 1/2 after {samples} pairs.")


if __name__ == "__main__":
    run()
