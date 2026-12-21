"""Reproduce the Cycle 74 observation and reserve claims with exact arithmetic."""

from collections import Counter
from fractions import Fraction
import json
from pathlib import Path


FIXTURE_PREFIX = "globalThis.renewalFixture = "


def load_fixture():
    text = Path(__file__).with_name("model.js").read_text(encoding="utf-8").strip()
    if not text.startswith(FIXTURE_PREFIX) or not text.endswith(";"):
        raise ValueError("Expected the shared browser fixture as a JSON assignment")
    return json.loads(text[len(FIXTURE_PREFIX):-1])


def check_worlds(model):
    outcomes = []
    for world in model["worlds"]:
        match = Fraction(world["match"])
        visible_match = match * Fraction(world["reveal_match"])
        visible_change = (1 - match) * Fraction(world["reveal_change"])
        observed = (visible_match, visible_change, 1 - visible_match - visible_change)
        mean = Fraction(-model["issue_loss"] + match * model["confirmed_credit"], model["ticks_per_unit"])
        outcomes.append((observed, mean))
    atoms = tuple(Fraction(count, 64) for count in (21, 5, 38))
    assert outcomes == [(atoms, Fraction(-33, 8)), (atoms, Fraction(11, 8))]
    return {"visible_counts_out_of_64": [21, 5, 38], "payout_per_issue": [str(mean) for _, mean in outcomes]}


def check_all_funded_prefixes(model):
    """Count joint outcome and action histories, aggregating equal integer ledgers."""
    start = model["initial_reserve"]
    loss = model["issue_loss"]
    credit = model["confirmed_credit"]
    # True match is available to this grader. The reserve sees only exposed matches.
    outcomes = ((True, True), (False, True), (True, False), (False, False))
    states = Counter({(start, 0): 1})
    worst = 0
    for _ in range(model["horizon"]):
        successor = Counter()
        for (available, actual), multiplicity in states.items():
            actions = (0, 1) if available >= loss else (0,)
            for issued in actions:
                for matches, revealed in outcomes:
                    next_available = available - issued * loss + issued * credit * (matches and revealed)
                    next_actual = actual + issued * (credit - loss if matches else -loss)
                    assert 0 <= next_available and -start <= next_available - start <= next_actual
                    worst = min(worst, next_actual)
                    successor[(next_available, next_actual)] += multiplicity
        states = successor
    assert worst == -start
    return {"turns": model["horizon"], "terminal_histories": sum(states.values()),
            "worst_payout_units": str(Fraction(worst, model["ticks_per_unit"]))}


def check_late_credit(model):
    """Compare the sample balance to an independent debit and settlement count."""
    issued, settled, revoked = set(), set(), set()
    initial = model["initial_reserve"]
    loss = model["issue_loss"]
    credit = model["confirmed_credit"]
    balances = []
    for event in model["sample"]:
        action, pair = event["action"], event["pair"]
        available = initial - loss * len(issued) + credit * len(settled)
        if action == "issue" and available >= loss:
            issued.add(pair)
        elif action == "revoke" and pair in issued - settled:
            revoked.add(pair)
        elif action == "confirm" and pair in issued - revoked:
            settled.add(pair)
        balance = initial - loss * len(issued) + credit * len(settled)
        assert balance == event["balance"]
        balances.append(balance)
    assert issued == {"A", "B", "C"} and settled == {"A"} and revoked == {"B"}
    return {"balances_in_quarter_units": balances, "credited_pairs": sorted(settled), "revoked_pairs": sorted(revoked)}


if __name__ == "__main__":
    fixture = load_fixture()
    print(json.dumps({"observational_twins": check_worlds(fixture),
                      "pathwise_reserve": check_all_funded_prefixes(fixture),
                      "late_credit_sample": check_late_credit(fixture)}, indent=2))
