# SPDX-License-Identifier: AGPL-3.0-only
"""Reproduce the finite Cycle 73 forecast decisions with exact fractions."""

from fractions import Fraction as F
from functools import cache
import json
from pathlib import Path


MODEL = json.loads(Path(__file__).with_name("model.json").read_text(encoding="utf-8"))
HAZARDS = tuple(F(value) for value in MODEL["hazards"])
EMISSIONS = tuple(F(value) for value in MODEL["compatibility_probabilities"])
THRESHOLD = F(MODEL["renewal_threshold"])
DEPTH = MODEL["suffix_depth"]


def transition(hazard, weights):
    low, high = weights
    return (1 - hazard) * low + hazard * high, hazard * low + (1 - hazard) * high


def observe(hazard, weights, compatible):
    predicted = transition(hazard, weights)
    return tuple(weight * (rate if compatible else 1 - rate)
                 for weight, rate in zip(predicted, EMISSIONS))


def forecast(components):
    mass = sum(sum(weights) for _, weights in components)
    positive = sum(sum(weight * rate for weight, rate in zip(transition(hazard, weights), EMISSIONS))
                   for hazard, weights in components)
    return positive / mass


@cache
def certificate(suffix):
    limits = []
    for hazard in HAZARDS:
        for mode in (0, 1):
            weights = F(1 - mode), F(mode)
            for symbol in suffix:
                weights = observe(hazard, weights, symbol == "1")
            limits.append(forecast(((hazard, weights),)))
    if min(limits) > THRESHOLD:
        return True
    if max(limits) <= THRESHOLD:
        return False
    return None


def advance(components, symbol):
    return tuple((hazard, observe(hazard, weights, symbol == "1")) for hazard, weights in components)


def verify():
    prior = tuple((hazard, (F(1, 4), F(1, 4))) for hazard in HAZARDS)
    count = 0
    certified = 0
    verified_examples = {}
    pending = [("", prior)]

    while pending:
        history, state = pending.pop()
        probability = forecast(state)
        decision = probability > THRESHOLD
        proved = certificate(history[-DEPTH:])
        if proved is not None:
            if proved != decision:
                raise SystemExit(f"Certificate contradicted the exact forecast for {history}.")
            certified += 1
        if history in MODEL["example_histories"]:
            expected = F(MODEL["example_histories"][history])
            if probability != expected or proved is not None:
                raise SystemExit(f"An example history did not match its expected ambiguous suffix: {history}.")
            verified_examples[history] = {"forecast": str(probability), "renew": decision}
        count += 1
        if len(history) < MODEL["history_limit"]:
            for symbol in "01":
                pending.append((history + symbol, advance(state, symbol)))
    if count != MODEL["expected_history_count"] or len(verified_examples) != len(MODEL["example_histories"]):
        raise SystemExit("The model did not cover the expected histories.")
    if certified != MODEL["expected_certified_count"]:
        raise SystemExit("The exact shortcut count differs from the recorded fixture.")

    stress = MODEL["unmodeled_hazard"]
    stressed_prediction = forecast(((F(stress["rate"]), (F(1, 2), F(1, 2))),))
    payout = 11 * stressed_prediction - 8
    if certificate(stress["suffix"]) is not True or payout != F(stress["expected_renewal_payoff"]):
        raise SystemExit("The assumed-filter decision no longer matches the stress example.")
    return {"histories": count, "verified_shortcuts": certified, "examples": verified_examples,
            "out_of_model_expected_renewal_payoff": str(payout)}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2, sort_keys=True))
