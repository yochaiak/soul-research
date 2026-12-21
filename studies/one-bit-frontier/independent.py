"""Check the stationary one-bit confidence frontier on exact policy grids."""
from fractions import Fraction as F
from itertools import product


def measures(policy, k, rho):
    entry_plus, entry_minus, retain_plus, retain_minus = policy
    e = (entry_plus + entry_minus) / 2
    f = (entry_plus - entry_minus) / 2
    t = 1 - (retain_plus + retain_minus) / 2
    g = (retain_minus - retain_plus) / 2
    a, b, c, d = e + t, rho * k * (f + g), rho * (f + g), 1 - k + k * (e + t)
    det = a * d - b * c
    if det == 0:
        return None
    return (e * d - b * rho * f) / det, (a * rho * f - c * e) / det


def main():
    count = 0
    parameters = [(F(0), F(1, 8)), (F(3, 4), F(1, 8)), (F(3, 4), F(1)),
                  (F(1, 2), F(0)), (F(31, 32), F(1, 3))]
    choices = [F(0), F(1, 4), F(1, 2), F(3, 4), F(1)]
    for k, rho in parameters:
        for policy in product(choices, repeat=4):
            model = measures(policy, k, rho)
            if model is None:
                continue
            p, v = model
            p = min(p, 1 - p)
            v = abs(v)
            assert 0 <= v <= p <= F(1, 2)
            envelope = (2 - k + k * rho ** 2 - 2 * (1 - k) * p) * v - 2 * rho * k * v ** 2
            assert envelope <= 2 * rho * p * (1 - p), (policy, k, rho, p, v)
            ceiling = rho / (1 - k * (1 - rho ** 2) / 2)
            assert v <= p * ceiling, (policy, k, rho, p, v)
            count += 1
    rho, k = F(1, 8), F(3, 4)
    assert rho / (1 - k * (1 - rho ** 2) / 2) == F(64, 323) < F(1, 5)
    print(f'{count} exact nondegenerate policy/parameter evaluations respect the frontier')
    print('At rho=1/8 and hazard=1/8, confidence ceiling 64/323 is below 1/5.')


if __name__ == '__main__':
    main()
