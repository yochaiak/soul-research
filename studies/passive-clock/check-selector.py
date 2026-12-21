"""A stationary one-bit value-dependent observation selector."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
import json


def experiment():
    signs = (-1, 1)
    hazard = F(1, 8)
    reliability = F(1, 8)
    reset = F(1, 2)
    negative_given_minus = (1 + reliability) / 2
    negative_given_plus = (1 - reliability) / 2
    hold = 1 - reset
    stay = 1 - hazard
    a = 1 - negative_given_minus * hold * stay
    b = negative_given_minus * hold * hazard
    c = negative_given_plus * hold * hazard
    d = 1 - negative_given_plus * hold * stay
    det = a * d - b * c
    u_minus = reset * (d * negative_given_minus + b * negative_given_plus) / det
    u_plus = reset * (a * negative_given_plus + c * negative_given_minus) / det
    stationary = {(-1, -1): u_minus / 2, (1, -1): u_plus / 2,
                  (-1, 1): (1 - u_minus) / 2, (1, 1): (1 - u_plus) / 2}

    next_law = defaultdict(F)
    for hidden, stored in stationary:
        for source, raw in product(signs, repeat=2):
            mass = stationary[hidden, stored]
            mass *= stay if hidden == source else hazard
            mass *= (1 + source * raw * reliability) / 2
            next_law[source, raw] += reset * mass
            next_law[source, max(raw, stored)] += hold * mass
    assert next_law == stationary and sum(stationary.values()) == 1

    def optimal_value(law):
        return sum(max(0, 3 * law[-1, observation] - 4 * law[1, observation])
                   for observation in signs)

    fresh = {(target, raw): (1 + target * raw * reliability) / 4
             for target, raw in product(signs, repeat=2)}
    posterior = u_minus / (u_minus + u_plus)
    assert posterior == F(963, 1670)
    assert optimal_value(stationary) == F(61, 4986) and optimal_value(fresh) == 0
    return {"reversal_hazard": str(hazard), "read_reliability": str(reliability),
            "reset_probability": str(reset), "negative_posterior": str(posterior),
            "fresh_negative_posterior": str(negative_given_minus),
            "selector_value": str(optimal_value(stationary)), "fresh_value": str(optimal_value(fresh))}


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2))
