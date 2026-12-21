"""Exact identification and selected-observation controls for a two-contact decision."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product

SIGNS = (-1, 1)
PAIRS = tuple(product(SIGNS, repeat=2))


def prob(raw, hidden, rho):
    return (1 + raw * hidden * rho) / 2


def reward(s):
    return 2 if s == -1 else -3


def observe(h, rho0, rho1, readiness):
    source = dict.fromkeys(PAIRS, F(0))
    timely = source.copy()
    first = dict.fromkeys(SIGNS, F(0))
    missed = first.copy()
    arrived_reward = defaultdict(F)
    missed_reward = first.copy()
    stop_reward = first.copy()
    for s, t, a, b in product(SIGNS, repeat=4):
        transition = 1 - h if s == t else h
        mass = transition * prob(a, s, rho0) * prob(b, t, rho1) / 2
        accepted = readiness(s, t, a, b)
        arrived, absent = mass * accepted, mass * (1 - accepted)
        first[a] += mass
        source[s, t] += arrived
        timely[a, b] += arrived
        missed[a] += absent
        arrived_reward[a, b] += arrived * reward(t)
        missed_reward[a] += absent * reward(s)
        stop_reward[a] += mass * reward(s)
    return source, timely, first, missed, dict(arrived_reward), missed_reward, stop_reward


def inverse_pair(table, rho0, rho1):
    total = sum(table.values())
    prior0 = sum(a * n for (a, _), n in table.items()) / rho0
    prior1 = sum(b * n for (_, b), n in table.items()) / rho1
    association = sum(a * b * n for (a, b), n in table.items()) / (rho0 * rho1)
    return {(s, t): (total + s * prior0 + t * prior1 + s * t * association) / 4
            for s, t in PAIRS}


def inverse_timely(timely, rho1):
    result = {}
    for a in SIGNS:
        mass = timely[a, 1] + timely[a, -1]
        final_sign_mass = (timely[a, 1] - timely[a, -1]) / rho1
        for b in SIGNS:
            signed_cell = (final_sign_mass + b * rho1 * mass) / 2
            result[a, b] = -(timely[a, b] + 5 * signed_cell) / 2
    return result


def inverse_first(table, rho0):
    mass = sum(table.values())
    sign_mass = (table[1] - table[-1]) / rho0
    return {a: -(n + 5 * (sign_mass + a * rho0 * mass) / 2) / 2 for a, n in table.items()}


def policy_value(first, timely_values, missed_values, stop_values, fee=F(0)):
    return sum(max(F(0), stop_values[a],
                   sum(max(0, timely_values[a, b]) for b in SIGNS)
                   + max(0, missed_values[a]) - fee * first[a])
               for a in SIGNS)


def true_value(observation, fee=F(0)):
    _, _, first, _, timely_rewards, missed_rewards, stop_rewards = observation
    return policy_value(first, timely_rewards, missed_rewards, stop_rewards, fee)


def validate_inversion():
    schedules = (
        lambda s, t, _a, _b: F(1, 2),
        lambda s, t, _a, _b: F(1) if s == t else F(1, 4),
        lambda s, t, _a, _b: F(1, 3) if s == -1 else F(2, 3),
        lambda s, t, _a, _b: F(0) if t == -1 else F(3, 7),
        lambda s, t, _a, _b: F(0),
        lambda s, t, _a, _b: F(1),
    )
    n, zero_first = 0, 0
    for h, rho0, rho1, schedule in product(
            (F(0), F(1, 8), F(1, 2), F(1)),
            (F(0), F(1, 8), F(1, 4), F(1)),
            (F(1, 16), F(1, 8), F(1, 3), F(1)), schedules):
        source, timely, first, missed, arrived_reward, missed_reward, stop_reward = observe(h, rho0, rho1, schedule)
        assert inverse_timely(timely, rho1) == arrived_reward
        if rho0:
            assert inverse_pair(timely, rho0, rho1) == source
            assert inverse_first(missed, rho0) == missed_reward
            assert inverse_first(first, rho0) == stop_reward
            assert policy_value(first, inverse_timely(timely, rho1), inverse_first(missed, rho0),
                                inverse_first(first, rho0), F(1, 128)) == policy_value(
                first, arrived_reward, missed_reward, stop_reward, F(1, 128))
        else:
            zero_first += 1
        n += 1
    print(f'{n} exact emission/readiness settings passed, with {zero_first} timely-only cases at rho0=0.')


def matched_raw_sensitive():
    def selection(_s, t, a, b):
        if a == b == -1:
            # Keep ready mass at half in this cell and set P(S1=- | ready,--)=11/20.
            return F(11, 40) / F(315, 518) if t == -1 else F(9, 40) / F(203, 518)
        return F(1, 2)

    h = rho = F(1, 8)
    plain = observe(h, rho, rho, lambda *_: F(1, 2))
    changed = observe(h, rho, rho, selection)
    assert plain[1:4] == changed[1:4]
    assert plain[0] != changed[0]
    assert inverse_pair(changed[1], rho, rho) != changed[0]
    assert inverse_timely(changed[1], rho) != changed[4]
    assert changed[4][-1, -1] == F(-259, 8192)
    assert changed[5][-1] == F(-5793, 296960)
    assert all(value < 0 for table in changed[4:] for value in table.values())
    fee = F(1, 128)
    plain_value = true_value(plain, fee)
    changed_value = true_value(changed, fee)
    assert plain_value == F(5, 4096)
    assert changed_value == true_value(changed) == 0
    print('Matched timely raw cells and first/miss counts at h=rho0=rho1=1/8; priced value 5/4096 versus 0.')


def zero_channel_examples():
    def state0_negative(s, _t, _a, _b):
        return F(1, 4) if s == -1 else F(3, 4)

    def state1_negative(_s, t, _a, _b):
        return F(1, 4) if t == -1 else F(3, 4)

    for rho0, rho1, schedule, changing_event in (
            (F(0), F(1, 8), state0_negative, 5), (F(1, 8), F(0), state1_negative, 4)):
        left = observe(F(1, 2), rho0, rho1, schedule)
        right = observe(F(1, 2), rho0, rho1, lambda *x: 1 - schedule(*x))
        assert left[1:4] == right[1:4]
        assert left[changing_event] != right[changing_event]
        assert left[9 - changing_event] == right[9 - changing_event]
        assert true_value(left) == (F(3, 8) if changing_event == 5 else 0)
        assert true_value(right) == (F(3, 8) if changing_event == 4 else 0)
    print('Paired examples hide missed payoff at rho0=0 and timely payoff at rho1=0.')


def information_witness():
    """Compute rational lower bounds using Pinsker and an upper bound on log."""
    q = F(1, 2)
    rho = F(1, 8)
    counts = []
    for interaction in (True, False):
        def ready(sign):
            def schedule(s, t, _a, _b):
                contrast = s*t if interaction else t
                return q * (1 + sign * contrast / 2)
            return schedule

        left = observe(F(1, 2), rho, rho, ready(1))
        right = observe(F(1, 2), rho, rho, ready(-1))
        assert left[2:4] == right[2:4]
        z = (rho * rho if interaction else rho) / 2
        assert sum(abs(left[1][cell] - right[1][cell]) for cell in PAIRS) / 2 == q * z
        # KL=q*z*log((1+z)/(1-z)). For 0<z<1, log <= 2z*(1+z^2/[3(1-z^2)]).
        upper_kl = 2 * q * z * z * (1 + z*z / (3*(1-z*z)))
        lower_n = 1 / (2 * upper_kl)
        counts.append(-(-lower_n.numerator // lower_n.denominator))
    assert counts == [8192, 128]
    print('Pinsker necessary counts at 75% two-law reliability: 8192 (full interaction), 128 (latest-state bias).')


def main():
    validate_inversion()
    matched_raw_sensitive()
    zero_channel_examples()
    information_witness()


if __name__ == '__main__':
    main()
