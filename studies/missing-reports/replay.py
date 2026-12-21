# SPDX-License-Identifier: AGPL-3.0-only
"""Exact checks for selective queue reports, ambiguity and resolution price."""
from fractions import Fraction as Q
from itertools import product


def interval(return_reported, absent_reported, odds_cap):
    a, b, gamma = return_reported, absent_reported, odds_cap
    return a / (a + gamma * b), gamma * a / (gamma * a + b)


def odds_ratio(a, b, q):
    return a * (1 - q) / (b * q)


def table(a, b, q):
    missing = 1 - a - b
    return (a, b, missing * q, missing * (1 - q))


def cold(q, scan):
    return q * scan


def action_cost(q, paid, value, scan, hold_probability):
    # Direct mixture over the two labels and two admissible terminal actions.
    r = hold_probability
    on_return = (1 - r) * scan + r * (paid + scan - value)
    on_absence = r * paid
    return q * on_return + (1 - q) * on_absence


def resolved_cost(q, paid, value, scan, fee):
    return q * (paid + scan - value) + fee


def known_cost(q, paid, value, scan):
    return min(action_cost(q, paid, value, scan, r) for r in (0, 1))


def affine_minimax(lines):
    """Find the global minimizer of a finite maximum on [0,1]."""
    points = {Q(0), Q(1)}
    for (u, v), (x, y) in product(lines, repeat=2):
        if u != x:
            intersection = (y - v) / (u - x)
            if 0 <= intersection <= 1:
                points.add(intersection)
    return min((max(slope * p + bias for slope, bias in lines), p) for p in points)


def check_cost_objectives():
    workload_cases = 0
    for value in (3, 5, 11):
        scan = value + 4
        for paid, gamma, a, b in product(
            range(1, value), (1, 2, 3, 5), (Q(1, 9), Q(1, 4), Q(1, 3)), (Q(1, 8), Q(1, 4), Q(2, 5))
        ):
            low, high = interval(a, b, gamma)
            q_cut = Q(paid, value)
            assert odds_ratio(a, b, low) == gamma
            assert odds_ratio(a, b, high) == Q(1, gamma)
            for q in (low, high, (low + high)/2):
                x, y, warm_missing, cold_missing = table(a, b, q)
                assert x == a and y == b and sum((x, y, warm_missing, cold_missing)) == 1
                assert Q(1, gamma) <= (a / warm_missing) / (b / cold_missing) <= gamma
            # Check members and nonmembers of a fixed rational grid independently.
            for j in range(1, 32):
                q = Q(j, 32)
                inside = Q(1, gamma) <= a * (1-q) / (b*q) <= gamma
                assert (low <= q <= high) == inside

            assert (low > q_cut) == ((value-paid)*a > gamma*paid*b)
            assert (high < q_cut) == (gamma*(value-paid)*a < paid*b)

            points = {low, high}
            if low <= q_cut <= high:
                points.add(q_cut)
            regret_lines = []
            for q in points:
                left = action_cost(q, paid, value, scan, 0) - known_cost(q, paid, value, scan)
                right = action_cost(q, paid, value, scan, 1) - known_cost(q, paid, value, scan)
                regret_lines.append((right-left, left))
            actual, r = affine_minimax(regret_lines)
            excess_hold = max(Q(0), paid - value * low)
            excess_drop = max(Q(0), value * high - paid)
            if excess_hold + excess_drop:
                expected = excess_hold * excess_drop / (excess_hold + excess_drop)
                assert r == excess_drop / (excess_hold + excess_drop)
            else:
                expected = 0
            assert actual == expected

            for fee in (Q(1, 2), Q(1), Q(3, 2), Q(2)):
                no_inspection_guarantee = max(
                    min(cold(q, scan) - action_cost(q, paid, value, scan, r) for q in points)
                    for r in (0, 1)
                )
                resolver_guarantee = min(cold(q, scan) - resolved_cost(q, paid, value, scan, fee) for q in points)
                uniform_gain = min(known_cost(q, paid, value, scan) - resolved_cost(q, paid, value, scan, fee)
                                   for q in points)
                worst_uninspected = min(max(action_cost(q, paid, value, scan, r) for q in points) for r in (0, 1))
                worst_resolved = max(resolved_cost(q, paid, value, scan, fee) for q in points)
                assert resolver_guarantee - no_inspection_guarantee == min(low*(value-paid), paid*(1-low)) - fee
                assert uniform_gain == min(low*(value-paid), paid*(1-high)) - fee
                assert worst_uninspected - worst_resolved == min(high*(value-paid), paid*(1-high)) - fee
            workload_cases += 1
    print(f'Exact delivery feasibility, minimax regret and three resolution criteria agree across {workload_cases} scope/price cases.')


def check_finite_audit():
    covered = 0
    for missing in range(1, 10):
        for audited in range(missing + 1):
            for confirmed in range(audited + 1):
                prefix = (1,) * confirmed + (0,) * (audited - confirmed)
                totals = {sum(prefix + hide) for hide in product((0, 1), repeat=missing-audited)}
                assert totals == set(range(confirmed, confirmed+missing-audited+1))
                covered += 1
        for cutoff in range(missing):
            almost_complete = (1,) * cutoff + (0,) * (missing-cutoff-1)
            assert tuple(sum(almost_complete + (remaining,)) > cutoff for remaining in (0, 1)) == (False, True)
    print(f'Exact finite missing-label identified interval agrees with all completions in {covered} audit profiles.')


def main():
    low, high = interval(Q(1, 4), Q(1, 4), 3)
    assert (low, high) == (Q(1, 4), Q(3, 4))
    assert table(Q(1, 4), Q(1, 4), low) == (Q(1, 4), Q(1, 4), Q(1, 8), Q(3, 8))
    assert table(Q(1, 4), Q(1, 4), high) == (Q(1, 4), Q(1, 4), Q(3, 8), Q(1, 8))
    regret, probability = affine_minimax(((Q(5, 4), Q(0)), (-Q(17, 4), Q(17, 4))))
    assert (probability, regret) == (Q(17, 22), Q(85, 88))
    print(f'Same observed queue reports, feasible missing-return probabilities: {low} and {high}.')
    print(f'With upkeep 4 and warm value 11, random keep {probability}, worst regret {regret} per missing report.')
    resolver_fee = Q(3, 2)
    assert (known_cost(low, 4, 11, 15), resolved_cost(low, 4, 11, 15, resolver_fee)) == (Q(15, 4), Q(7, 2))
    assert (known_cost(high, 4, 11, 15), resolved_cost(high, 4, 11, 15, resolver_fee)) == (Q(7), Q(15, 2))
    print('Resolution price caps: maximin savings 7/4, uniform improvement 1, minimax absolute work 1.')
    print('At fee 3/2 the resolver improves low-world cost 15/4 to 7/2 and worsens high-world cost 7 to 15/2.')
    check_cost_objectives()
    check_finite_audit()


if __name__ == '__main__':
    main()
