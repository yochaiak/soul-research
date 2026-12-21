from collections import defaultdict
from fractions import Fraction as F
from itertools import product

SIGN = (-1, 1)
STATES = tuple(product(SIGN, repeat=2))
REGIMES = tuple(product(SIGN, repeat=3))


def sign_probability(value, mean):
    return (1 + value * mean) / 2


def transition(x, y, arrival, clock, memory):
    if clock == "write":
        return (arrival, x if memory == "gate" else y)
    if clock == "exchange" and memory == "material":
        return (y, x)
    return (x, y)


def direct_impulse(arm):
    # Fix the assigned impulse at +1 using global sign symmetry.
    distribution = dict.fromkeys(STATES, F(1, 4))
    responses = []
    for lag in range(11):
        updated = defaultdict(F)
        for (x, y), mass in distribution.items():
            for clock in ("write", "exchange", "hold"):
                for raw in SIGN:
                    input_mass = (
                        F(int(raw == 1)) if lag == 0 and arm != "blocked stimulus" else F(1, 2)
                    )
                    memory = "material" if arm != "blocked bond" else "uncoupled"
                    updated[transition(x, y, raw, clock, memory)] += mass * input_mass / 3
        distribution = updated
        responses.append(tuple(sum(pair[axis] * mass for pair, mass in distribution.items()) for axis in (0, 1)))
    return responses


def stationary(k, rho, memory):
    d = 3 - 2 * k
    determinant = 9 - 9 * k + k * k
    if memory == "gate":
        a, b, c = rho / d, rho * k / (d * d), rho * rho * k / d
    else:
        a = rho * d / determinant
        b = rho * k / determinant
        c = rho * k * b
    law = {(s, x, y): (1 + s * (a * x + b * y) + c * x * y) / 8 for s, x, y in REGIMES}
    updated = defaultdict(F)
    for (s, x, y), mass in law.items():
        for next_s, raw in STATES:
            probability = sign_probability(next_s, k * s) * sign_probability(raw, rho * next_s)
            for clock in ("write", "exchange", "hold"):
                xp, yp = transition(x, y, raw, clock, memory)
                updated[next_s, xp, yp] += mass * probability / 3
    assert law == updated
    return law


def branch_statistics(law, xy):
    pos, neg = law[1, 1, xy], law[-1, 1, xy]
    mass = pos + neg
    return 2 * mass, (pos - neg) / mass if mass else F(0)


def garble(gate, material):
    gate_branches = {xy: branch_statistics(gate, xy) for xy in SIGN}
    material_branches = {xy: branch_statistics(material, xy) for xy in SIGN}
    agreement_ratio = material_branches[1][0] / gate_branches[1][0]
    recreated = defaultdict(F)
    for (s, x, y), mass in gate.items():
        xy = x * y
        choose_agreement = agreement_ratio if xy == 1 else F(0)
        for dest_branch, branch_mass in ((1, choose_agreement), (-1, 1 - choose_agreement)):
            if mass * branch_mass == 0:
                continue
            source_mean = gate_branches[xy][1]
            target_mean = material_branches[dest_branch][1]
            assert 0 <= target_mean <= source_mean
            damping = target_mean / source_mean if source_mean else F(0)
            for output_sign in SIGN:
                recreated[s, output_sign, output_sign * dest_branch] += (
                    mass * branch_mass * sign_probability(output_sign, damping * x)
                )
    assert all(recreated[idx] == mass for idx, mass in material.items())


def decisions(law):
    accuracy = sum(max(law[1, x, y], law[-1, x, y]) for x, y in STATES)
    return accuracy


def adaptive_age_counterexample():
    rho, k = F(1, 8), F(3, 4)
    raw_law = defaultdict(F)
    selected_law = defaultdict(F)
    for current_s, prior_s, old, new in product(SIGN, repeat=4):
        mass = F(1, 2) * sign_probability(prior_s, k * current_s)
        mass *= sign_probability(old, rho * prior_s) * sign_probability(new, rho * current_s)
        raw_law[current_s, new] += mass
        # Here the retained observation is still raw. Its age depends on values.
        selected_law[current_s, max(old, new)] += mass

    def value(law):
        return sum(max(F(0), 2 * law[-1, observation] - 3 * law[1, observation]) for observation in SIGN)

    assert value(raw_law) == 0
    assert value(selected_law) == F(21, 2048)
    assert selected_law[-1, -1] / (selected_law[-1, -1] + selected_law[1, -1]) == F(45, 74)
    return value(raw_law), value(selected_law)


def main():
    free = direct_impulse("material")
    assert free[:2] == [(F(1, 3), F(0)), (F(1, 9), F(1, 9))]
    # Characteristic polynomial lambda^2 - lambda + 1/9.
    assert all(tuple(b - a / 9 for a, b in zip(free[i], free[i + 1])) == free[i + 2]
               for i in range(len(free) - 2))
    assert direct_impulse("blocked stimulus") == [(0, 0)] * 11
    assert direct_impulse("blocked bond") == [(F(1, 3) * F(2, 3)**lag, 0) for lag in range(11)]
    checked = 0
    for k in (F(i, 24) for i in range(25)):
        for rho in (F(j, 16) for j in range(17)):
            gate, material = (stationary(k, rho, memory) for memory in ("gate", "material"))
            garble(gate, material)
            checked += 1
    print(f"{checked} exact untagged stationary model pairs and garbling kernels reproduced.")
    print("Both intervention controls and the two-root recurrence matched over 11 lags.")
    for hazard in (F(0), F(1, 256), F(1, 32), F(1, 8), F(1, 2)):
        k = 1 - 2 * hazard
        gate, material = (stationary(k, F(1, 8), memory) for memory in ("gate", "material"))
        print(f"h={hazard}: same-write {decisions(gate)}, material {decisions(material)}")
    raw, retained = adaptive_age_counterexample()
    print(f"Value-dependent age witness: fresh {raw}, adaptive {retained}.")


if __name__ == "__main__":
    main()
