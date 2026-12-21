"""Enumerate two-contact policies from a joint latent-world event table."""
from fractions import Fraction as F
from itertools import product

SIGNS = (-1, 1)
BITS = (0, 1)
DECISIONS = [('stop', act) for act in BITS]
DECISIONS += [('buy', *actions) for actions in product(BITS, repeat=3)]
SCENARIOS = tuple(product(DECISIONS, repeat=2))


def emission(state, raw):
    return F(8 + state * raw, 16)


def payoff(state):
    return 2 if state == -1 else -3


def table(hazard, readiness):
    """Accumulate unconditional reward mass by first sign and terminal event."""
    values = {first: {'now': F(0), 'miss': F(0), -1: F(0), 1: F(0)} for first in SIGNS}
    ready_by_first = dict.fromkeys(SIGNS, F(0))
    for state, flip, first in product(SIGNS, (False, True), SIGNS):
        chance = (hazard if flip else 1 - hazard) * emission(state, first) / 2
        ready = readiness(state, flip, first)
        values[first]['now'] += chance * payoff(state)
        values[first]['miss'] += chance * (1 - ready) * payoff(state)
        ready_by_first[first] += chance * ready
        current = -state if flip else state
        for raw in SIGNS:
            values[first][raw] += chance * ready * emission(current, raw) * payoff(current)
    return values, {first: 2 * mass for first, mass in ready_by_first.items()}


def probabilities(hazard, arrival, flip_masses):
    def readiness(state, flip, _first):
        mass = flip_masses[state]
        if flip:
            return mass / hazard if hazard else F(0)
        return (arrival - mass) / (1 - hazard) if hazard != 1 else F(0)
    return readiness


def values_by_policy(values, charge):
    branch = {}
    for first in SIGNS:
        cell = values[first]
        branch[first] = {
            policy: (policy[1] * cell['now'] if policy[0] == 'stop' else
                     sum(act * cell[key] for act, key in zip(policy[1:], ('miss', -1, 1))) - charge / 2)
            for policy in DECISIONS
        }
    return tuple(branch[-1][left] + branch[1][right] for left, right in SCENARIOS)


def model(hazard, arrival, charge, flip_masses):
    totals, ready_by_first = table(hazard, probabilities(hazard, arrival, flip_masses))
    assert ready_by_first == {-1: arrival, 1: arrival}
    return values_by_policy(totals, charge)


def robust_check(hazard, arrival, charge):
    lo = max(0, hazard + arrival - 1)
    hi = min(hazard, arrival)
    near_neutral = min(hi, max(lo, arrival / 2))
    restricted_vertices = [model(hazard, arrival, charge, {-1: r, 1: r}) for r in (lo, hi)]
    enlarged_vertices = [model(hazard, arrival, charge, {-1: minus, 1: plus})
                         for minus, plus in product((lo, hi), repeat=2)]
    restricted = max(map(min, zip(*restricted_vertices)))
    enlarged = max(map(min, zip(*enlarged_vertices)))

    # A feasible single law bounds every policy, hence also randomized ones.
    assert restricted == max(model(hazard, arrival, charge, {-1: near_neutral, 1: near_neutral}))
    assert enlarged == max(model(hazard, arrival, charge, {-1: hi, 1: lo}))
    gross_sym = (15 * arrival - 78 * min(hazard, 1 - hazard)) / 256
    minus = (15 * arrival - 351 * hi + 273 * lo) / 256
    plus = (-63 * arrival - 273 * hi + 351 * lo) / 256
    assert restricted == max(0, gross_sym - charge) / 2
    assert enlarged == (max(0, minus - charge) + max(0, plus - charge)) / 2
    assert enlarged <= restricted
    return restricted, enlarged


def witness():
    h, q, c = F(1, 64), F(1, 2), F(1, 512)

    def readiness(state, _flip, raw):
        if raw == 1:
            return F(1, 2)
        return F(17, 36) if state == -1 else F(15, 28)

    totals, ready_by_first = table(h, readiness)
    assert ready_by_first == {-1: q, 1: q}
    assert all(value < 0 for branch in totals.values() for value in branch.values())
    assert max(values_by_policy(totals, 0)) == 0
    assert max(values_by_policy(totals, c)) == 0
    narrow, larger = robust_check(h, q, c)
    assert narrow == F(185, 16384) and larger == F(97, 32768)
    print(f'At h={h}, q={q}, c={c}: reversal-only {narrow}, state/reversal {larger}, raw-dependent optimum 0.')


def main():
    hazards = (F(0), F(1, 64), F(1, 8), F(5, 26), F(1, 2), F(21, 26), F(7, 8), F(1))
    arrivals = (F(0), F(1, 128), F(1, 8), F(1, 4), F(1, 2), F(3, 4), F(13, 20), F(63, 64), F(1))
    charges = (F(0), F(1, 512), F(1, 128), F(1, 32), F(1))
    checked = 0
    for h, q, c in product(hazards, arrivals, charges):
        robust_check(h, q, c)
        checked += 1
    assert robust_check(F(1, 8), F(3, 4), F(1, 256)) == (F(1, 1024), 0)
    print(f'Checked {checked} exact panels with {len(SCENARIOS)} terminal/attempt policies per model.')
    print('A common feasible adverse law also bounds arbitrary mixtures in both stated uncertainty sets.')
    witness()


if __name__ == '__main__':
    main()
