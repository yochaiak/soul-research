"""Exact decision tree with readiness conditional on the latent transition."""
from fractions import Fraction as F
from itertools import product

SIGNS = (-1, 1)
HAZARD = F(1, 8)


def emission(hidden, sign):
    return (1 + F(hidden * sign, 8)) / 2


def reward(hidden):
    return 2 if hidden == -1 else -3


def conditional_tree(first, completes, charge, oracle_charge):
    before = ready_before = failed_before = ready_mass = mass = F(0)
    after = {-1: F(0), 1: F(0)}
    for state, following, second in product(SIGNS, repeat=3):
        flips = state != following
        w = emission(state, first) * emission(following, second) * (HAZARD if flips else 1 - HAZARD) / 2
        r = completes(flips)
        mass += w
        ready_mass += w * r
        before += w * reward(state)
        ready_before += w * r * reward(state)
        failed_before += w * (1 - r) * reward(state)
        after[second] += w * r * reward(following)
    gain_after = sum(max(0, value) for value in after.values())
    skip = max(0, before)
    attempt = gain_after + max(0, failed_before) - charge * mass
    check = max(0, ready_before, gain_after - charge * ready_mass) + max(0, failed_before) - oracle_charge * mass
    return mass, ready_mass, after, skip, attempt, check


def scores(completes, charge, oracle_charge):
    branches = [conditional_tree(sign, completes, charge, oracle_charge) for sign in SIGNS]
    fixed = max(sum(b[3] for b in branches), sum(b[4] for b in branches))
    gate = sum(max(b[3:5]) for b in branches)
    all_modes = sum(max(b[3:]) for b in branches)
    return fixed, gate, all_modes


def terminal_contributions(effective_hazard):
    return {
        (first, second): sum(
            emission(state, first) * emission(following, second)
            * (effective_hazard if state != following else 1 - effective_hazard)
            * reward(following) / 2
            for state, following in product(SIGNS, repeat=2)
        )
        for first, second in product(SIGNS, repeat=2)
    }


def main():
    benefit = F(21, 1024)
    priced = 0
    for q, c, d in product((F(0), F(1, 2), F(3, 4), F(1)),
                           (F(0), F(1, 128), F(3, 256), benefit, F(1, 32)),
                           (F(0), F(1, 512), F(1, 128))):
        fixed, blind, all_modes = scores(lambda _: q, c, d)
        assert fixed == max(0, q * benefit / 2 - c)
        assert blind == max(0, q * benefit - c) / 2
        assert all_modes == max(0, q * benefit - c, q * max(0, benefit - c) - d) / 2
        if 0 < c < benefit:
            assert (all_modes > blind) == (d < min((1 - q) * c, q * (benefit - c)))
        priced += 1
    print(f'{priced} exact charged settings matched, including q=0, q=1 and c at the intrinsic benefit.')

    c = F(1, 128)
    exogenous = scores(lambda _: F(1, 2), c, F(0))
    coupled_policy = lambda flips: F(1) if flips else F(3, 7)
    for first, expected in [(-1, (-F(9, 1024), -F(167, 1024))), (1, (-F(87, 1024), -F(249, 1024)))]:
        mass, ready_mass, joint_after, *_ = conditional_tree(first, coupled_policy, c, F(0))
        assert ready_mass / mass == F(1, 2)
        assert tuple(value * 2 for value in joint_after.values()) == expected
    assert exogenous[:2] == (0, F(5, 4096))
    assert scores(coupled_policy, c, F(0)) == (0, 0, 0)
    assert scores(coupled_policy, F(0), F(0)) == (0, 0, 0)
    print(f'Same q=1/2 conditional on either first sign and charge {c}: independent blind gate {exogenous[1]}, reversal-coupled optimum 0 even with free reads and a free readiness flag.')

    for hazard in (*[F(i, 32) for i in range(17)], F(5, 26)):
        cells = terminal_contributions(hazard)
        two_negative = cells[-1, -1]
        assert two_negative == (39 * (1 - 2 * hazard) - 24) / 512
        assert two_negative == max(cells.values())
    assert terminal_contributions(F(5, 26))[-1, -1] == 0
    print('With timely-branch hazard h in [0,1/2], the best terminal cell is (39*(1-2*h)-24)/512, with zero at h=5/26.')


if __name__ == '__main__':
    main()
