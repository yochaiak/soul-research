# SPDX-License-Identifier: AGPL-3.0-only
"""Independent arithmetic for the Cycle 69 retained-sign model."""

from collections import defaultdict
from fractions import Fraction
from itertools import product
import json
from math import comb
from pathlib import Path


def trace_law(model, stop, replace):
    parity = Fraction(model["source_parity_agrees_with_class"])
    gibbs = Fraction(model["gibbs_match_probability"])
    prior = Fraction(model["source_class_prior_positive"])
    memory_match = parity * gibbs + (1 - parity) * (1 - gibbs)
    chance = defaultdict(Fraction)
    for source, memory, *reads in product("+-", repeat=5):
        weight = prior if source == "+" else 1 - prior
        if replace:
            weight /= 2
        else:
            weight *= memory_match if memory == source else 1 - memory_match
        for sign in reads:
            weight *= gibbs if sign == memory else 1 - gibbs
        recorded = reads[:2] if stop and reads[0] == reads[1] else reads
        chance["".join(recorded), source] += weight
    return chance


def observe(chance):
    traces = {}
    for trace, _ in chance:
        traces[trace] = chance[trace, "+"] + chance[trace, "-"]
    accuracy = sum(max(chance[trace, "+"], chance[trace, "-"]) for trace in traces)
    reads = sum(len(trace) * mass for trace, mass in traces.items())
    return accuracy, reads, traces


def fixed_accuracy(n, agree, memory_match):
    power = sum(comb(n, count) * agree ** count * (1 - agree) ** (n - count)
                for count in range(n // 2 + 1, n + 1))
    if n % 2 == 0:
        power += comb(n, n // 2) * (agree * (1 - agree)) ** (n // 2) / 2
    return (1 - memory_match) + (2 * memory_match - 1) * power


def reproduce(model):
    fixed, fixed_reads, _ = observe(trace_law(model, stop=False, replace=False))
    adaptive, reads, traces = observe(trace_law(model, stop=True, replace=False))
    cleared, cleared_reads, other_traces = observe(trace_law(model, stop=True, replace=True))
    if (reads, traces) != (cleared_reads, other_traces) or sum(traces.values()) != 1:
        raise ValueError("The replacement did not preserve the unlabeled trace law.")
    if fixed != adaptive:
        raise ValueError("The adaptive tally changed the expected classification.")
    gibbs = Fraction(model["gibbs_match_probability"])
    parity = Fraction(model["source_parity_agrees_with_class"])
    memory_match = parity * gibbs + (1 - parity) * (1 - gibbs)
    share_of_threes = (reads - 1) / 2
    one = fixed_accuracy(1, gibbs, memory_match)
    three = fixed_accuracy(3, gibbs, memory_match)
    matched = (1 - share_of_threes) * one + share_of_threes * three
    # Coupling starts at mean energy zero. Gibbs refresh ends at 1 − 2p
    # in coupling units. Quenching returns the interaction to zero.
    net_work_per_contact = 2 * gibbs - 1
    return {
        "fixed_three_accuracy": str(fixed),
        "adaptive_accuracy": str(adaptive),
        "adaptive_reads": str(reads),
        "independent_replacement_accuracy": str(cleared),
        "matched_prechosen_accuracy": str(matched),
        "net_work_avoided_in_coupling_units": str((fixed_reads - reads) * net_work_per_contact),
        "refresh_opportunities_avoided": str((fixed_reads - reads) * 3),
        "adaptive_trace_law": {trace: str(mass) for trace, mass in sorted(traces.items())},
    }


if __name__ == "__main__":
    fixture = Path(__file__).with_name("model.json")
    model = json.loads(fixture.read_text(encoding="utf-8"))
    result = reproduce(model)
    if result != model["expected"]:
        raise SystemExit("Recorded result differs from the finite model.")
    print(json.dumps(result, indent=2, sort_keys=True))
