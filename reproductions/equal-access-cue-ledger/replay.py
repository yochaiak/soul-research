#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Exact synthetic regrade of local cue observations and transport costs."""

import json
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path
from typing import NamedTuple, Optional


class Arm(NamedTuple):
    name: str
    coupled: bool
    flip: Fraction
    audit: bool


class Observation(NamedTuple):
    address: int
    cue: int
    untouched: Optional[bool]


def admitted_records(width, ticks, prepared, arm):
    """Sum literal source, independent sign and hidden tick histories."""
    env = Counter()
    p = arm.flip.numerator
    q = arm.flip.denominator - p
    for flips in product((0, 1), repeat=ticks):
        count = sum(flips)
        weight = p**count * q**(ticks - count)
        if weight:
            env[count % 2, count == 0 if arm.audit else None] += weight

    records = Counter()
    for bank in product((0, 1), repeat=width):
        source = bank[prepared]
        for fair in (0, 1):
            stored = source if arm.coupled else fair
            for (parity, untouched), weight in env.items():
                for address, target in enumerate(bank):
                    observed = Observation(address, stored ^ parity, untouched)
                    records[observed, target, source] += weight
    return records


def infer_cue(observed, prepared, arm):
    """Specialize the exact local implication from the public fixture."""
    if observed.address == prepared and arm.coupled:
        if arm.flip == 0 or observed.untouched is True:
            return observed.cue
    return None


def grade(records, arm, prepared, roundtrip):
    weights = sum(records.values())
    observations = Counter()
    support = {}
    for (observed, target, _), count in records.items():
        observations[observed] += count
        support[observed] = support.get(observed, 0) | (1 << target)

    local = exact = agreement = false_guess = 0
    for (observed, target, source), count in records.items():
        # A conventional exact observer tests whether both target bits are
        # possible on the very same observation. The public model is identical.
        literal = {1: 0, 2: 1, 3: None}[support[observed]]
        decision = infer_cue(observed, prepared, arm)
        if decision != literal:
            raise AssertionError((arm.name, observed, literal, decision))

        if decision is None:
            answer = target  # the authorized query after a charged round trip
        else:
            answer = decision
            local += count
        exact += count * (answer == target)
        agreement += count * (observed.cue == source)
        false_guess += count * (observed.address == prepared and
                                observed.cue != target)

    if exact != weights:
        raise AssertionError((arm.name, "wrong exact response"))
    if any(sum(count for observed, count in observations.items()
               if observed.cue == bit) * 2 != weights for bit in (0, 1)):
        raise AssertionError("cue marginal changed")

    local = Fraction(local, weights)
    remote = 1 - local
    return (
        local, remote * roundtrip, (1 + remote) * roundtrip, 1 + remote,
        Fraction(agreement, weights), 1 - Fraction(false_guess, weights),
    ), observations


def main():
    source = Path(__file__).with_name("fixture.json")
    spec = json.loads(source.read_text(encoding="utf-8"))
    width = spec["far_bank_bits"]
    prepared = spec["prepared_address"]
    ticks = spec["idle_ticks"]
    route = 2 * spec["corridor_hops_each_way"]
    p = Fraction(spec["noisy_flip_probability"])
    if not (spec["schema"] == 1 and width > 1 and 0 <= prepared < width
            and ticks >= 2 and route > 0 and 0 < p < 1):
        raise ValueError("unsupported fixture")

    arms = (
        Arm("clean cue", True, Fraction(0), False),
        Arm("clean replacement", False, Fraction(0), False),
        Arm("hidden noise cue", True, p, False),
        Arm("hidden noise replacement", False, p, False),
        Arm("audited noise cue", True, p, True),
        Arm("audited noise replacement", False, p, True),
    )
    flip_even = (1 + (1 - 2*p)**ticks) / 2
    no_flip = (1 - p)**ticks
    expected = (
        (Fraction(1, width), Fraction(1)),
        (0, Fraction(1, 2)),
        (0, flip_even),
        (0, Fraction(1, 2)),
        (no_flip / width, flip_even),
        (0, Fraction(1, 2)),
    )

    print(f"{width} source bits, {route} hops per round trip, {ticks} idle ticks")
    print("arm | local exact probability | query hops | total hops | "
          "far reads | cue agreement | unchecked shortcut accuracy")
    previous = None
    for arm, (expected_local, expected_agreement) in zip(arms, expected):
        records = admitted_records(width, ticks, prepared, arm)
        row, observed_counts = grade(records, arm, prepared, route)
        local, _, _, _, agreement, guess_accuracy = row
        if (local, agreement) != (expected_local, expected_agreement):
            raise AssertionError((arm.name, row))
        if guess_accuracy != 1 - (1 - expected_agreement) / width:
            raise AssertionError((arm.name, guess_accuracy))
        if arm.coupled:
            previous = observed_counts
        elif observed_counts != previous:
            raise AssertionError((arm.name, "current observations changed"))
        print(arm.name + " | " + " | ".join(map(str, row)))

    print(f"fresh without prefetch | 0 | {route} | {route} | 1 | n/a | n/a")
    print(f"Each arm initializes {width} far bits, waits {ticks} ticks, "
          "reads one query address and emits one answer.")
    print("Prepared arms each draw one reference bit, write/read/reset "
          f"one local cue, and schedule {ticks} idle steps.")
    print(f"Expected local flip events in a noisy hold: {ticks * p}")
    print("Audited arms additionally initialize/read/reset one flag "
          f"and update it at {ticks} idle steps.")
    print("Both exact observers agree on every observation and costed action.")
    print("Each paired cue removal preserves the complete allowed-record law.")
    print("The ledger contains simulated operations; device measurements are unavailable.")


if __name__ == "__main__":
    main()
