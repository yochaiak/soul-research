#!/usr/bin/env python3
"""Compare held-workflow inquiry under equal black-box evidence and budgets."""

from __future__ import annotations

import json
import random
from collections import Counter, deque
from dataclasses import dataclass
from itertools import chain, islice
from pathlib import Path


@dataclass(frozen=True)
class Machine:
    reset: str
    commands: dict
    edges: dict

    def observe(self, word):
        state = self.reset
        response = []
        for symbol in word:
            state, emitted = self.edges[state][self.commands[symbol]]
            response.append(emitted)
        return response


def build_workflow(bits, horizon, seed, edit=None):
    generator = random.Random(seed)
    command_ids = generator.sample(range(1_000, 100_000), 2)
    commands = {bit: f"action-{code}" for bit, code in zip("01", command_ids)}
    state_ids = generator.sample(range(100_000, 900_000), 2**horizon)
    names = (f"state-{seed:x}-{code}" for code in state_ids)
    reset = next(names)
    sink = next(names)
    edges = {sink: {command: (sink, 0) for command in commands.values()}}
    queue = deque([("", reset)])
    outputs = iter(bits)
    while queue:
        prefix, state = queue.popleft()
        edges[state] = {}
        for bit, command in commands.items():
            word = prefix + bit
            response = int(next(outputs))
            terminal = len(word) == horizon
            target = sink if terminal else next(names)
            edges[state][command] = (target, response ^ (word == edit))
            if not terminal:
                queue.append((word, target))
    if next(outputs, None) is not None:
        raise ValueError("unused fixture output")
    return Machine(reset, commands, edges)


def scan_words(horizon, first=None):
    if first is None:
        indices = range(2**horizon)
    else:
        index = int(first, 2)
        indices = chain((index,), range(index), range(index + 1, 2**horizon))
    for index in indices:
        yield format(index, f"0{horizon}b")


@dataclass(frozen=True)
class Result:
    decision: str
    probes: int
    witness: dict | None = None


def check_current(observe_pair, order, budget, complete_size):
    probes = 0
    for word in islice(order, budget):
        probes += 1
        reference, held = observe_pair(word)
        if reference != held:
            return Result("refute", probes, {"word": word, "reference": reference, "held": held})
    return Result("equivalent" if probes == complete_size else "refuse", probes)


def ensure(condition, description):
    if not condition:
        raise ValueError(description)


def record(stats, result, horizon):
    stats["pairs"] += 1
    stats[result.decision] += 1
    stats["probes"] += result.probes
    stats["resets"] += 2 * result.probes
    stats["commands"] += 2 * horizon * result.probes


def compare(panel, grades):
    counters = {}
    by_scenario = {}
    blind_false_accepts = Counter()
    donor_cost = Counter()
    history_lookups = Counter()
    retained_words = 0
    for lane in panel["lanes"]:
        horizon = lane["horizon"]
        positions = 2**horizon
        bits = lane["reference_bits"]
        reference = build_workflow(bits, horizon, lane["reference_recoding"])
        donor = build_workflow(bits, horizon, lane["donor"]["recoding"], lane["donor"]["edit"])

        def observe_donor(word):
            return reference.observe(word), donor.observe(word)

        learned = check_current(observe_donor, scan_words(horizon), positions, positions)
        ensure(learned.decision == "refute", "donor had no observed counterexample")
        record(donor_cost, learned, horizon)
        first = learned.witness["word"]
        # Both consumers get the same donor observation. A conventional
        # move-to-front cache stores and retrieves the same witnessed key.
        conventional_cache = {lane["id"]: first}
        retained_words += 1
        for sample, case in enumerate(lane["held"]):
            held = build_workflow(bits, horizon, case["recoding"], case["edit"])
            ensure(held.reset != reference.reset, "the held state names were not recoded")

            def observe_held(word):
                return reference.observe(word), held.observe(word)

            grade = grades[lane["id"]][sample]["shortest"]
            for budget_id, budget in (("one", 1), ("half", positions // 2), ("full", positions)):
                methods = {
                    "cold": scan_words(horizon),
                    "transfer": scan_words(horizon, first),
                    "warm": scan_words(horizon, conventional_cache[lane["id"]]),
                }
                results = {}
                for name, order in methods.items():
                    result = check_current(observe_held, order, budget, positions)
                    results[name] = result
                    ensure(result.probes <= budget, "probe budget exceeded")
                    ensure(result.decision != "refute" or result.witness == grade,
                           "observed refutation differed from the frozen literal grade")
                    ensure(result.decision != "equivalent" or grade is None,
                           "false equivalence against the frozen literal grade")
                    ensure(budget_id != "full" or result.decision != "refuse",
                           "full budget left a pair unclassified")
                    record(counters.setdefault((budget_id, name), Counter()), result, horizon)
                    if budget_id == "full":
                        scenario = case["scenario"]
                        by_scenario.setdefault((scenario, name), Counter())["probes"] += result.probes
                    if name != "cold":
                        history_lookups[budget_id, name] += 1
                ensure(results["transfer"] == results["warm"], "matched reuse methods diverged")
                if budget_id == "one" and grade is not None and results["transfer"].decision != "refute":
                    blind_false_accepts[case["scenario"]] += 1
    return counters, by_scenario, blind_false_accepts, donor_cost, history_lookups, retained_words


def main():
    root = Path(__file__).parent
    panel = json.loads((root / "held.json").read_text(encoding="utf-8"))
    grades = json.loads((root / "grade.json").read_text(encoding="utf-8"))
    counters, scenarios, blind, donor, lookups, retained = compare(panel, grades)
    print("budget method pairs equivalent refute refuse probes resets commands history_lookups")
    for (budget, method), counts in counters.items():
        print(budget, method, *(counts[key] for key in
              ("pairs", "equivalent", "refute", "refuse", "probes", "resets", "commands")),
              lookups[budget, method])
    print("full budget probes per scenario")
    for (scenario, method), counts in sorted(scenarios.items()):
        print(scenario, method, counts["probes"])
    print("donor acquisition", *(donor[key] for key in ("pairs", "probes", "resets", "commands")))
    print("retained donor words", retained)
    print("blind one-prior-probe false accepts", sum(blind.values()), dict(sorted(blind.items())))


if __name__ == "__main__":
    main()
