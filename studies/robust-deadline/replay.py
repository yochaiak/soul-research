"""Exact readiness-dependence controls for the binary two-read decision."""
from fractions import Fraction as F
from itertools import product

SIGN = (-1, 1)
RHO = F(1, 8)


def emission(state, observation):
    return (1 + RHO * state * observation) / 2


def reward(state):
    return 2 if state == -1 else -3


def cells(q, r_minus, r_plus):
    """Payoff mass conditional on the first sign, joint with timely second sign."""
    result = {}
    for first, second in product(SIGN, repeat=2):
        mass = F(0)
        for state, ready_flip in zip(SIGN, (r_minus, r_plus)):
            # Uniform prior and marginal probability 1/2 of either first
            # sign cancel in the first-state posterior.
            first_weight = emission(state, first)
            mass += first_weight * (
                (q - ready_flip) * emission(state, second) * reward(state)
                + ready_flip * emission(-state, second) * reward(-state)
            )
        result[first, second] = mass
    return result


def endpoints(h, q):
    return max(F(0), h + q - 1), min(h, q)


def assert_frontiers():
    trials = 0
    hazards = [F(0), F(1, 64), F(1, 8), F(5, 26), F(1, 2), F(3, 4), F(1)]
    rates = [F(0), F(1, 8), F(1, 2), F(3, 4), F(1)]
    charges = [F(0), F(1, 512), F(1, 256), F(1, 32)]
    for h, q, charge in product(hazards, rates, charges):
        lo, hi = endpoints(h, q)
        adverse = min(hi, max(lo, q / 2))
        reverse_only = cells(q, adverse, adverse)
        good_neg = max(F(0), (15 * q - 78 * h) / 256)
        good_pos = max(F(0), (15 * q - 78 * (1 - h)) / 256)
        assert all(reverse_only[first, 1] <= 0 for first in SIGN)
        assert max(F(0), reverse_only[-1, -1]) == good_neg
        assert max(F(0), reverse_only[1, -1]) == good_pos
        robust_ex_ante = (max(0, good_neg - charge) + max(0, good_pos - charge)) / 2
        achieved_at_ends = []
        for ready_flip in (lo, hi):
            timely = cells(q, ready_flip, ready_flip)
            obtained = sum(timely[first, -1] - charge for first, good in zip(SIGN, (good_neg, good_pos)) if good > charge) / 2
            achieved_at_ends.append(obtained)
        assert min(achieved_at_ends) == robust_ex_ante

        state_based = cells(q, hi, lo)
        for r_minus, r_plus in product((lo, hi), repeat=2):
            candidate = cells(q, r_minus, r_plus)
            assert all(state_based[key] <= candidate[key] for key in state_based)
        assert state_based[-1, -1] == (15 * q - 351 * hi + 273 * lo) / 256
        assert state_based[1, -1] == (15 * q - 351 * (q - lo) + 273 * (q - hi)) / 256
        trials += 1
    print(f"{trials} exact hazard, readiness and charge panels confirm the least-favorable bounds.")


def witness():
    h, q, c = F(1, 8), F(3, 4), F(1, 256)
    state_ready = {(-1, True): F(1), (-1, False): F(5, 7),
                   (1, True): F(0), (1, False): F(6, 7)}
    for state in SIGN:
        assert state_ready[state, True] * h + state_ready[state, False] * (1 - h) == q
    timely_cells = cells(q, h, F(0))
    conditional_joint = {signs: value / (2 * q) for signs, value in timely_cells.items()}
    assert tuple(conditional_joint.values()) == (F(-87, 1024), F(-249, 1024), F(-217, 1024), F(-1157, 3072))
    observed_flip = h * (state_ready[-1, True] + state_ready[1, True]) / (2 * q)
    assert observed_flip == F(1, 12)
    reversal_net = ((15 * q - 78 * h) / 256 - c) / 2
    assert reversal_net == F(1, 1024)
    assert all(value < 0 for value in conditional_joint.values())
    print(f"At h={h}, q={q}, c={c}: reversal-only guarantee {reversal_net}, state-dependent guarantee 0.")
    print(f"Timely flip rate {observed_flip}; negative/negative timely joint payoff {conditional_joint[-1, -1]}.")


if __name__ == '__main__':
    assert_frontiers()
    witness()
