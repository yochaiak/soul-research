from fractions import Fraction as F
from itertools import product

SIGNS = (-1, 1)
READS = tuple(product(SIGNS, repeat=2))
HAZARD = F(1, 8)
RELIABILITY = F(1, 8)


def act_value(hidden):
    return 2 if hidden == -1 else -3


def observed_prob(hidden, sign):
    return (1 + RELIABILITY * sign * hidden) / 2


def payoff_cells():
    early = {}
    late = {}
    for first in SIGNS:
        early[first] = sum(F(1, 2) * observed_prob(s0, first) * act_value(s0) for s0 in SIGNS)
        for second in SIGNS:
            late[first, second] = sum(
                F(1, 2) * observed_prob(s0, first)
                * (1 - HAZARD if s0 == s1 else HAZARD)
                * observed_prob(s1, second) * act_value(s1)
                for s0, s1 in READS
            )
    return early, late


def tagged_by_enumeration(early, late, q, charge, lead_cost):
    """Enumerate terminal actions and each first-contact mode from joint rewards."""
    modes = ("skip", "try", "screen")
    options = []
    fixed = []
    for terminal in product((0, 1), repeat=4):
        paths = dict(zip(READS, terminal))
        for fallback in product((0, 1), repeat=2):
            early_action = dict(zip(SIGNS, fallback))
            for chosen_modes in product(modes, repeat=2):
                net = F(0)
                for first, mode in zip(SIGNS, chosen_modes):
                    immediate = early[first] * early_action[first]
                    on_success = sum(late[first, second] * paths[first, second] for second in SIGNS)
                    if mode == "skip":
                        net += immediate
                    elif mode == "try":
                        net += q * on_success + (1 - q) * immediate - charge / 2
                    else:
                        # A readiness check is paid whenever chosen. A confirmed
                        # timely branch may buy or skip the second observation.
                        on_ready = max(immediate, on_success - charge / 2)
                        net += q * on_ready + (1 - q) * immediate - lead_cost / 2
                options.append((net, chosen_modes))
                if chosen_modes in (("try", "try"), ("skip", "skip")):
                    fixed.append(net)
    return (
        max(net for net, _ in options),
        max(net for net, selected in options if "screen" not in selected),
        max(fixed),
    )


def untagged_by_enumeration(early, late, q):
    """Six vertex parameters: two first cells and four second transitions."""
    optimum = F(0)
    for state in product((0, 1), repeat=6):
        first_active = dict(zip(SIGNS, state[:2]))
        second_active = dict(zip(product((0, 1), SIGNS), state[2:]))
        early_value = sum(early[first] * first_active[first] for first in SIGNS)
        late_value = sum(
            late[first, second] * second_active[first_active[first], second]
            for first, second in READS
        )
        optimum = max(optimum, (1 - q) * early_value + q * late_value)
    return optimum


def main():
    early, late = payoff_cells()
    assert early == {-1: F(-3, 32), 1: F(-13, 32)}
    assert late == dict(zip(READS, map(F, ("21/2048", "-293/2048", "-213/2048", "-539/2048"))))
    gross = 2 * late[-1, -1]
    checked = 0
    phases = (F(0), F(1, 8), F(1, 2), F(3, 4), F(64, 71), F(19, 20), F(1))
    for q, charge, lead in product(phases, [F(0), F(1, 256), F(3, 256), F(1, 32)],
                                    [F(0), F(1, 512), F(1, 128)]):
        exact = tagged_by_enumeration(early, late, q, charge, lead)
        closed = (
            max(F(0), q * gross - charge, q * max(F(0), gross - charge) - lead) / 2,
            max(F(0), q * gross - charge) / 2,
            max(F(0), q * gross / 2 - charge),
        )
        assert exact == closed
        checked += 1
    for q in (*phases, *(F(i, 81) for i in range(82))):
        assert untagged_by_enumeration(early, late, q) == max(F(0), F(213, 2048) * q - F(3, 32))
    print(f"Checked {checked} priced tagged panels against all legal terminal decisions and first-contact modes.")
    print("Checked 89 untagged deadline settings against all 64 vertex controllers.")
    q, charge, lead = F(3, 4), F(3, 256), F(1, 512)
    best, blind_gate, fixed = tagged_by_enumeration(early, late, q, charge, lead)
    assert (best, blind_gate, fixed) == (F(19, 8192), F(15, 8192), F(0))
    print(f"Deadline q={q}, c={charge}, d={lead}: optimized tagged {best}; no lead {blind_gate}; fixed {fixed}.")
    print(f"At q={q}, free tagged gain {q*late[-1,-1]}, free untagged optimum {untagged_by_enumeration(early, late, q)}.")
    print("Counters are modeled reward units, with completion independent of hidden states and signs.")


if __name__ == "__main__":
    main()
