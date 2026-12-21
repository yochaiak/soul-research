"""Enumerate the exact two-contact phase-blind decision envelope."""
from fractions import Fraction as F
from itertools import product

SIGNS = (-1, 1)
BITS = (0, 1)
READ = F(1, 8)
HAZARD = F(1, 8)


def emission(source, raw):
    return (1 + READ * source * raw) / 2


def action_value(source):
    return 2 if source == -1 else -3


def policy_values(first, second, decide):
    one = two = F(0)
    for source, raw in product(SIGNS, repeat=2):
        mass = emission(source, raw) / 2
        state = first[int(raw == 1)]
        one += mass * action_value(source) * decide[state]
        for next_source, next_raw in product(SIGNS, repeat=2):
            move = 1 - HAZARD if source == next_source else HAZARD
            new_state = second[2 * state + int(next_raw == 1)]
            two += mass * move * emission(next_source, next_raw) * action_value(next_source) * decide[new_state]
    return one, two


def main():
    pairs = [policy_values(first, second, decision)
             for first in product(BITS, repeat=2)
             for second in product(BITS, repeat=4)
             for decision in product(BITS, repeat=2)]
    retained_positive = policy_values((0, 1), (0, 1, 1, 1), (1, 0))
    assert retained_positive == (F(-3, 32), F(21, 2048))
    assert (0, 0) in pairs
    for q in (F(0), F(64, 71), F(1)):
        actual = max((1 - q) * early + q * late for early, late in pairs)
        assert actual == max(0, (213 * q - 192) / 2048)
    print(f'{len(pairs)} deterministic protocols checked at the three envelope endpoints.')
    print(f'Early value {retained_positive[0]}, late value {retained_positive[1]}, crossover 64/71.')
    print('The stochastic cube is separately affine; the maximum occurs at a deterministic vertex.')


if __name__ == '__main__':
    main()
