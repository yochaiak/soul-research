# SPDX-License-Identifier: AGPL-3.0-only
"""Exact paired-status decision model with same-scope cold reuse."""
from fractions import Fraction as Q
from itertools import combinations, product


WORLD = tuple(product((0, 1), repeat=2))


def masses(left, right, overlap):
    return {
        (0, 0): 1 - left - right + overlap,
        (0, 1): right - overlap,
        (1, 0): left - overlap,
        (1, 1): overlap,
    }


def plans(fees, union_fee):
    discard = 'discard'
    hold = 'hold'
    use_second = 'use-second'
    choices = {'discard': lambda b: (0, 0), 'hold': lambda b: (1, 0)}
    for i, fee in enumerate(fees):
        j = 1 - i
        for on_no in (discard, hold, use_second):
            def read(bits, i=i, j=j, fee=fee, on_no=on_no):
                if bits[i] or on_no == hold:
                    return 1, fee
                if on_no == use_second:
                    return bits[j], fee + fees[j]
                return 0, fee
            choices[f'bit-{i}-then-{on_no}'] = read
    choices['union'] = lambda bits: (int(any(bits)), union_fee)
    return choices


def savings(law, choices, rebuild, upkeep):
    """Direct expected cost over each truth table, including every lookup fee."""
    values = {}
    ordinary = sum(weight * rebuild for bits, weight in law.items() if any(bits))
    for label, plan in choices.items():
        actual = Q(0)
        for bits in WORLD:
            maintain, inspection = plan(bits)
            work = inspection + (upkeep if maintain else rebuild * int(any(bits)))
            actual += law[bits] * work
        values[label] = ordinary - actual
    return values


def predicted(left, right, overlap, fees, cp, value, upkeep):
    union = left + right - overlap
    branch_opts = []
    for i, (p, q) in enumerate(((left, right), (right, left))):
        positive_once = p * (value-upkeep)
        unseen_on_no = q - overlap
        when_no = max(0, value * unseen_on_no - upkeep * (1-p),
                      (value-upkeep) * unseen_on_no - fees[1-i] * (1-p))
        branch_opts.append(-fees[i] + positive_once + when_no)
    return max(0, value*union-upkeep), tuple(branch_opts), union*(value-upkeep)-cp


def max_regret_pair(low, high):
    """Exact minimax over the convex hull of the endpoint-regret vectors."""
    optim_low, optim_high = max(low.values()), max(high.values())
    regrets = {label: (optim_low-payoff, optim_high-high[label]) for label, payoff in low.items()}
    best = min((max(pair), label, label, Q(1)) for label, pair in regrets.items())
    for (label_a, a), (label_b, b) in combinations(regrets.items(), 2):
        denominator = (a[0]-a[1]) - (b[0]-b[1])
        if not denominator:
            continue
        fraction_a = (b[1]-b[0]) / denominator
        if 0 <= fraction_a <= 1:
            combined = tuple(fraction_a*x +(1-fraction_a)*y for x, y in zip(a, b))
            best = min(best, (max(combined), label_a, label_b, fraction_a))
    return best, regrets


def example():
    p = Q(1, 2)
    value, upkeep = 8, 6
    fees, union_fee = (Q(1, 2), Q(1, 2)), Q(13, 20)
    choices = plans(fees, union_fee)
    joint = masses(p, p, Q(1, 4))
    values = savings(joint, choices, value, upkeep)
    best_single = max(values[x] for x in values if 'bit' in x and 'use-second' not in x)
    best_sequence = max(values[x] for x in values if 'bit' in x)
    assert (6-best_single, 6-best_sequence, 6-values['union']) == (Q(11, 2), Q(21, 4), Q(103, 20))
    short_circuit_fee = fees[0] + (1-p) * fees[1]
    assert short_circuit_fee == Q(3, 4)
    # low overlap makes the union certain; high overlap makes it costless to infer from one bit.
    low = savings(masses(p, p, Q(0)), choices, value, upkeep)
    high = savings(masses(p, p, p), choices, value, upkeep)
    best, regrets = max_regret_pair(low, high)
    assert best == (Q(13, 24), 'hold', 'union', Q(1, 6))
    # Any mixed policy pays at least this weighted endpoint regret.
    weights = (Q(47, 60), Q(13, 60))
    assert min(sum(w*r for w, r in zip(weights, pair)) for pair in regrets.values()) == best[0]
    assert value - max(low.values()) == Q(value, 2) - high['hold'] == 6
    for i in range(41):
        overlap = Q(i, 80)
        at_x = savings(masses(p, p, overlap), choices, value, upkeep)
        mixed = at_x['hold']/6 + at_x['union']*Q(5, 6)
        assert max(at_x.values()) - mixed <= best[0]
    print('Same marginal rates: overlap 0 implies union 1 and overlap 1/2 implies union 1/2.')
    print('Independent demand case: cold 6, best single 11/2, optimal sequential 21/4, joint OR 103/20.')
    print('Unknown overlap: minimax regret 13/24 using OR 5/6 and blind keep 1/6.')
    print('Unknown overlap: minimax absolute work 6 from blind keep; the regret mix is a different objective.')


def finite_check():
    cases = 0
    probabilities = (Q(1, 6), Q(1, 3), Q(1, 2), Q(2, 3), Q(5, 6))
    for left, right, fee1, fee2, fee_union, upkeep in product(
        probabilities, probabilities, (Q(1, 4), Q(1, 2)), (Q(1, 4), Q(3, 4)),
        (Q(1, 3), Q(2, 3)), (2, 4, 6)
    ):
        lower, upper = max(0, left+right-1), min(left, right)
        choices = plans((fee1, fee2), fee_union)
        for overlap in (lower, (lower+upper)/2, upper):
            law = masses(left, right, overlap)
            assert sum(law.values()) == 1 and min(law.values()) >= 0
            computed = savings(law, choices, 8, upkeep)
            blind, sequence, joint = predicted(left, right, overlap, (fee1, fee2), fee_union, 8, upkeep)
            assert blind == max(computed['discard'], computed['hold'])
            assert joint == computed['union']
            for i, expected in enumerate(sequence):
                assert expected == max(value for name, value in computed.items() if name.startswith(f'bit-{i}'))
            cases += 1
    print(f'Exact whole-plan cost enumeration matched the conditional rules across {cases} joint models.')


def check_unpaired_finite():
    profiles = 0
    for count in range(1, 8):
        possibilities = {}
        for paired in product(WORLD, repeat=count):
            left = sum(bit1 for bit1, _ in paired)
            right = sum(bit2 for _, bit2 in paired)
            intersection = sum(bit1 * bit2 for bit1, bit2 in paired)
            possibilities.setdefault((left, right), set()).add(intersection)
        for (left, right), outcomes in possibilities.items():
            assert outcomes == set(range(max(0, left+right-count), min(left, right)+1))
            profiles += 1
    print(f'All finite pairings recover the exact unpaired intersection bounds in {profiles} cohort profiles.')


if __name__ == '__main__':
    example()
    finite_check()
    check_unpaired_finite()
