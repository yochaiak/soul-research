"""Exact finite ledger for retention under a verified incompatibility budget."""

from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from itertools import combinations, product


@dataclass(frozen=True)
class Step:
    fresh: int
    storage: int
    lookup: int
    local: int

    @property
    def failure_cost(self):
        return self.storage + self.lookup

    @property
    def gain(self):
        return self.fresh - self.failure_cost - self.local


def robust_policy(steps):
    """Return (extra work against cold, action), before the next class is seen."""
    @cache
    def solve(position, allowances):
        remaining = len(steps) - position
        if not remaining:
            return 0, "done"
        if allowances > remaining:
            return solve(position, remaining)
        step = steps[position]
        cold = solve(position + 1, allowances)[0]
        probe = -step.gain + cold  # compatible outcome preserves allowance
        if allowances:
            rejected = step.failure_cost + solve(position + 1, allowances - 1)[0]
            probe = max(probe, rejected)
        return (probe, "try") if probe < cold else (cold, "cold")

    return solve


def admissible_paths(horizon, budget):
    return tuple(path for path in product((False, True), repeat=horizon) if sum(path) <= budget)


def trace(steps, path, budget, strategy):
    """On cold steps the policy receives no compatibility classification."""
    costs = []
    actions = []
    for position, (step, invalid) in enumerate(zip(steps, path)):
        action = strategy(position, budget)
        if action == "cold":
            cost = step.fresh
        elif invalid:
            cost = step.failure_cost + step.fresh
            budget -= 1
        else:
            cost = step.failure_cost + step.local
        costs.append(cost)
        actions.append(action)
    return sum(costs), tuple(actions)


def exhaustive_trees(length):
    """Enumerate deterministic trees without using the Bellman recurrence."""
    if length == 0:
        return (None,)
    subtrees = exhaustive_trees(length - 1)
    return (tuple(("cold", t) for t in subtrees)
            + tuple(("try", left, right) for left in subtrees for right in subtrees))


def tree_cost(tree, steps, path):
    total = 0
    for step, invalid in zip(steps, path):
        if tree[0] == "cold":
            total += step.fresh
            tree = tree[1]
        elif invalid:
            total += step.fresh + step.failure_cost
            tree = tree[2]
        else:
            total += step.failure_cost + step.local
            tree = tree[1]
    return total


def best_fixed_cost(steps, paths):
    indices = tuple(range(len(steps)))
    best = None
    for length in range(len(steps) + 1):
        for subset in combinations(indices, length):
            cost = max(trace(steps, path, len(steps),
                             lambda i, _: "try" if i in subset else "cold")[0]
                       for path in paths)
            if best is None or cost < best[0]:
                best = cost, subset
    return best


def check_uniform_gate():
    panels = 0
    for length in range(9):
        for failures in range(length + 1):
            for f, g in product(range(5), range(1, 7)):
                step = Step(f + g + 1, f, 0, 1)
                solve = robust_policy((step,) * length)
                expected = min(0, failures * f - (length - failures) * g)
                assert solve(0, failures)[0] == expected
                panels += 1
    return panels


def check_variable_gate():
    panels = 0
    trees = exhaustive_trees(3)
    # Includes unprofitable compatible repairs, which the planner may skip.
    points = (
        Step(7, 1, 0, 1),
        Step(7, 1, 2, 6),
        Step(5, 0, 1, 1),
        Step(6, 2, 1, 3),
    )
    for steps in product(points, repeat=3):
        for budget in range(4):
            paths = admissible_paths(3, budget)
            optimal = min(max(tree_cost(tree, steps, path) for path in paths)
                          for tree in trees)
            predicted = robust_policy(steps)(0, budget)[0] + sum(s.fresh for s in steps)
            assert optimal == predicted
            panels += 1
    return panels


def check_iteration():
    # First certificate acquisition is charged equally to all three routes.
    initial_acquisition = 15
    steps = (Step(15, 1, 1, 11), Step(15, 1, 1, 11), Step(15, 1, 1, 9))
    budget = 1
    paths = admissible_paths(len(steps), budget)
    solve = robust_policy(steps)
    dynamic = {
        path: trace(steps, path, budget, lambda i, b: solve(i, b)[1])
        for path in paths
    }
    assert {cost for cost, _ in dynamic.values()} == {41}
    assert dynamic[(False, False, False)][1] == ("try", "try", "cold")
    assert dynamic[(True, False, False)][1] == ("try", "try", "try")
    fixed_cost, fixed_subset = best_fixed_cost(steps, paths)
    assert fixed_cost + initial_acquisition == 58
    assert fixed_subset == (0, 1, 2)
    cold_cost = initial_acquisition + sum(step.fresh for step in steps)
    assert cold_cost == 60
    for mask in range(7):
        assert max(trace(steps, path, budget,
                         lambda i, _: "try" if mask & (1 << i) else "cold")[0]
                   for path in paths) + initial_acquisition >= cold_cost
    assert solve(0, 1)[0] == -4
    # All allowed states are freshly proved or admitted under checked deltas.
    # Only the least-cost schedule differs, never the certified answer.

    no_bound = robust_policy(steps)
    assert no_bound(0, len(steps)) == (0, "cold")
    forced_probe = trace(steps, (True,) * len(steps), len(steps), lambda i, b: "try")
    assert forced_probe[0] + initial_acquisition == 66


def check_unseen_change():
    # Feasible 2x2 tables with margins 2 have both off-diagonal cells equal x.
    # The exact aggregate payoff in C84's cap example is 3 - 5*x.
    F = Fraction
    old_limit, revised_limit = F(2, 5), F(1)
    old_payoff = 3 - 5 * old_limit
    changed_payoff = 3 - 5 * revised_limit
    assert old_payoff == 1 and changed_payoff == -2
    # Retired proof versus conservatively repaired proof use the same known cap.
    assert old_payoff - 5 * (revised_limit - old_limit) == changed_payoff


if __name__ == "__main__":
    uniform = check_uniform_gate()
    variable = check_variable_gate()
    check_iteration()
    check_unseen_change()
    print(f"{uniform:,} uniform minimax cost panels match the closed form.")
    print(f"{variable:,} varying-cost panels agree with exhaustive deterministic policy trees.")
    print("Bounded-drift iteration: all-in cold 60, best fixed probe set 58, online minimax 56.")
    print("An equally informed conventional memoizer reaches the same 56.")
    print("Without a drift bound: cold is minimax at 60; trying every step can cost 66.")
    print("Under an unverified same-support cap revision, the old +1 guarantee can become -2.")
