from collections import defaultdict
from fractions import Fraction as F
from itertools import product

SIGNS = (-1, 1)
BITS = (0, 1)


def stationary(k, rho, entry_neg, entry_pos, exit_neg, exit_pos):
    """A two-by-two solve, followed by a direct four-state transition check."""
    entry = (entry_pos + entry_neg) / 2
    exit_ = (exit_pos + exit_neg) / 2
    entry_signal = rho * (entry_pos - entry_neg) / 2
    exit_signal = rho * (exit_pos - exit_neg) / 2
    traffic = entry + exit_
    signal = entry_signal + exit_signal
    relaxation = 1 - k + k * traffic
    determinant = traffic * relaxation - k * signal**2
    if determinant == 0:
        assert traffic == 0
        p, v = F(1, 2), F(0)
    else:
        p = (entry * relaxation - k * signal * entry_signal) / determinant
        v = (traffic * entry_signal - signal * entry) / determinant

    law = {(s, 1): (p + s * v) / 2 for s in SIGNS}
    law.update({(s, 0): F(1, 2) - law[s, 1] for s in SIGNS})
    assert min(law.values()) >= 0 and sum(law.values()) == 1
    updated = defaultdict(F)
    entry_rule = {-1: entry_neg, 1: entry_pos}
    exit_rule = {-1: exit_neg, 1: exit_pos}
    for (s, q), mass in law.items():
        for next_s, wave in product(SIGNS, repeat=2):
            offered = mass * (1 + k * s * next_s) * (1 + rho * next_s * wave) / 4
            bit_one = entry_rule[wave] if q == 0 else 1 - exit_rule[wave]
            updated[next_s, 1] += offered * bit_one
            updated[next_s, 0] += offered * (1 - bit_one)
    assert law == updated
    return p, v


def independent_likelihood_selection(k, rho, p, v):
    """Greedy exact fractional mass selection among the four observed cells."""
    cells = []
    for q, wave in product(BITS, SIGNS):
        weights = {
            s: (p + k * s * v if q else 1 - p - k * s * v)
            * (1 + rho * s * wave) / 4 for s in SIGNS
        }
        mass = sum(weights.values())
        if mass:
            cells.append((mass, (weights[1] - weights[-1]) / mass))
    remaining, max_v = p, F(0)
    for mass, mean in sorted(cells, key=lambda item: item[1], reverse=True):
        take = min(remaining, mass)
        max_v += take * mean
        remaining -= take
    assert remaining == 0
    return max_v


def boundary_polynomial(k, rho, p, v):
    a = 2 - k + k * rho**2 - 2 * (1 - k) * p
    return (a - 2 * rho * k * v) * v - 2 * rho * p * (1 - p)


def replay_lattice():
    policies, witnesses = 0, 0
    grid = tuple(F(i, 4) for i in range(5))
    for k, rho in product((F(0), F(1, 2), F(3, 4), F(15, 16)),
                          (F(0), F(1, 8), F(1, 2), F(1))):
        limit = rho / (1 - k * (1 - rho**2) / 2)
        for policy in product(grid, repeat=4):
            p, v = stationary(k, rho, *policy)
            p, v = min(p, 1 - p), abs(v)
            assert v <= independent_likelihood_selection(k, rho, p, v)
            assert boundary_polynomial(k, rho, p, v) <= 0
            assert v <= p * limit
            policies += 1
        for alpha in (F(0), F(1, 4096), *grid[1:]):
            p, v = stationary(k, rho, F(0), alpha, F(1), F(0))
            assert boundary_polynomial(k, rho, p, v) == 0
            assert v == independent_likelihood_selection(k, rho, p, v)
            witnesses += 1
    return policies, witnesses


def main():
    policies, witnesses = replay_lattice()
    print(f"Verified {policies} exact stationary updates, including all deterministic maps for 16 environments.")
    print(f"Verified {witnesses} exact attaining policies and greedy selector agreements.")
    k, rho = F(3, 4), F(1, 8)
    limit = rho / (1 - k * (1 - rho**2) / 2)
    assert limit == F(64, 323) < F(1, 5)
    print(f"C76 asymmetric confidence requirement 1/5 exceeds stationary supremum {limit}.")
    p, v = stationary(k, rho, F(0), F(1, 16), F(1), F(0))
    value = 16 * v - 3 * p
    assert value == F(313, 89629) > 0 and rho < F(3, 16) < v / p
    print(f"At threshold 3/16 the fixed map enters on plus at rate 1/16; p={p}, v={v}, net={value}.")


if __name__ == "__main__":
    main()
