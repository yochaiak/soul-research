"""Exact comparison of fresh and independently aged binary observations."""
from fractions import Fraction
from itertools import combinations, product
import json
from math import prod


def words(size):
    return list(product((-1, 1), repeat=size))


def binary_mass(sign, mean):
    return (1 + sign * mean) / 2


def direct(current, ages, persistence, reliability):
    states = words(len(ages))
    gaps = [ages[0], *(b - a for a, b in zip(ages, ages[1:]))]
    masses = {
        hidden: prod(binary_mass(now * before, persistence**delay)
                     for now, before, delay in zip(hidden, (current, *hidden), gaps))
        for hidden in states
    }
    return {
        observed: sum(masses[hidden] * prod(binary_mass(answer * state, reliability)
                                           for answer, state in zip(observed, hidden))
                      for hidden in states)
        for observed in states
    }


def transform(fresh, ages, persistence):
    gaps = [ages[0], *(b - a - 1 for a, b in zip(ages, ages[1:]))]
    result = dict.fromkeys(fresh, Fraction(0))
    for flips in fresh:
        mass = prod(binary_mass(flip, persistence**delay) for flip, delay in zip(flips, gaps))
        if not mass:
            continue
        suffix = [prod(flips[:index+1]) for index in range(len(flips))]
        for observation, weight in fresh.items():
            shifted = tuple(answer * flip for answer, flip in zip(observation, suffix))
            result[shifted] += mass * weight
    return result


def main():
    equalities = 0
    for persistence, reliability in [(Fraction(0), Fraction(1)),
                                      (Fraction(3, 4), Fraction(2, 3)),
                                      (Fraction(-1, 3), Fraction(4, 5)),
                                      (Fraction(1), Fraction(2, 7))]:
        for size in range(1, 5):
            for current in (-1, 1):
                fresh = direct(current, range(size), persistence, reliability)
                for ages in combinations(range(7), size):
                    aged = direct(current, ages, persistence, reliability)
                    assert sum(aged.values()) == 1
                    assert transform(fresh, ages, persistence) == aged, (persistence, reliability, current, ages)
                    equalities += 1
    print(json.dumps({'conditional_joint_distributions': equalities, 'max_slots': 4, 'max_age': 6,
                      'current_states': [-1, 1], 'exact': True}, indent=2))


if __name__ == '__main__':
    main()
