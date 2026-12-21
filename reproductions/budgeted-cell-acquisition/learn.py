"""Active bounded-table inspection with an exact prior-independent budget."""

import argparse
from collections import Counter, deque
from itertools import product
import json
from random import Random
from statistics import median
from time import perf_counter_ns


def enumerate_worlds(row_totals, column_totals, upper):
    width = len(column_totals)
    row_options = []
    for row, total in enumerate(row_totals):
        options = (tuple(values) for values in product(*(range(v + 1) for v in upper[row * width:(row + 1) * width])))
        row_options.append(tuple(values for values in options if sum(values) == total))

    def build(row, left, flat):
        if row == len(row_totals):
            if not any(left):
                yield flat
            return
        for values in row_options[row]:
            if all(a <= b for a, b in zip(values, left, strict=True)):
                yield from build(row + 1, tuple(b - a for a, b in zip(values, left, strict=True)), flat + values)

    return tuple(build(0, column_totals, ()))


def forest_complement(rows, cols, prices, eligible):
    parent = list(range(rows + cols))

    def find(vertex):
        while parent[vertex] != vertex:
            parent[vertex] = parent[parent[vertex]]
            vertex = parent[vertex]
        return vertex

    purchased = []
    for edge in sorted(eligible, key=lambda cell: (-prices[cell], cell)):
        row, col = divmod(edge, cols)
        a, b = find(row), find(rows + col)
        if a == b:
            purchased.append(edge)
        else:
            parent[a] = b
    return tuple(purchased)


class Table:
    """A small exact observation model. Query outputs are individual cell values."""

    def __init__(self, rows, cols, bounds, prices):
        self.worlds = enumerate_worlds(rows, cols, bounds)
        if not self.worlds:
            raise ValueError('empty feasible snapshot')
        self.prices = prices
        self.rows = len(rows)
        self.cols = len(cols)
        self.initial = (1 << len(self.worlds)) - 1
        self.value_sets = []
        for edge in range(len(prices)):
            groups = {}
            for index, reality in enumerate(self.worlds):
                value = reality[edge]
                groups[value] = groups.get(value, 0) | (1 << index)
            self.value_sets.append(groups)
        self.branches = {}
        self.worst = {}

    def choices(self, state):
        if state not in self.branches:
            choices = {}
            for edge, values in enumerate(self.value_sets):
                outcomes = tuple(group & state for group in values.values() if group & state)
                if len(outcomes) > 1:
                    choices[edge] = outcomes
            self.branches[state] = choices
        return self.branches[state]

    def guaranteed(self, state):
        if state.bit_count() <= 1:
            return 0, ()
        if state not in self.worst:
            costs = {edge: self.prices[edge] + max(self.guaranteed(child)[0] for child in children)
                     for edge, children in self.choices(state).items()}
            best = min(costs.values())
            self.worst[state] = best, tuple(edge for edge, total in costs.items() if total == best)
        return self.worst[state]

    def inspect(self, reality, planner, allowed_budget=None, observer=None):
        if not 0 <= reality < len(self.worlds):
            raise ValueError('invalid oracle world')
        state = self.initial
        expenditure = queries = 0
        while state.bit_count() > 1:
            edge = planner(state)
            if edge not in self.choices(state):
                raise AssertionError('inspection does not distinguish a possible world')
            value = self.worlds[reality][edge] if observer is None else observer(edge)
            state &= self.value_sets[edge][value]
            expenditure += self.prices[edge]
            queries += 1
            if allowed_budget is not None and expenditure + self.guaranteed(state)[0] > allowed_budget:
                raise AssertionError('inspection would exceed the prior-independent budget')
        if state != 1 << reality:
            raise AssertionError('certificate excludes the actual table')
        return expenditure, queries, state.bit_length() - 1


def weighted_count(state, weights):
    total = 0
    while state:
        leaf = state & -state
        total += weights[leaf.bit_length() - 1]
        state -= leaf
    return total


class ExpectedPlanner:
    """Exact expected work among plans preserving the minimax budget."""

    def __init__(self, graph, weights, shallow=False, constrained=True):
        self.graph = graph
        self.weights = weights
        self.shallow = shallow
        self.constrained = constrained
        self.mass = {}
        self.best = {}

    def mass_at(self, state):
        if state not in self.mass:
            self.mass[state] = weighted_count(state, self.weights)
        return self.mass[state]

    def optimum(self, state):
        if state.bit_count() <= 1:
            return 0, None
        if state not in self.best:
            choices = self.graph.choices(state)
            scored = []
            allowed = self.graph.guaranteed(state)[1] if self.constrained else choices
            for edge in allowed:
                children = choices[edge]
                cost = self.graph.prices[edge] * self.mass_at(state)
                if self.shallow:
                    cost += sum(self.graph.guaranteed(child)[0] * self.mass_at(child) for child in children)
                else:
                    cost += sum(self.optimum(child)[0] for child in children)
                scored.append((cost, edge))
            self.best[state] = min(scored)
        return self.best[state]

    def choose(self, state):
        return self.optimum(state)[1]


def anonymous_scope(graph, world, rng):
    """The hidden oracle keeps its coordinates while receipts expose query prices."""
    n = graph.rows
    if graph.cols != n:
        raise ValueError('fixture expects square role signatures')
    row_order = rng.sample(range(n), n)
    col_order = rng.sample(range(n), n)
    prices = tuple(graph.prices[row * n + col] for row in row_order for col in col_order)
    relabeled = tuple(graph.worlds[world][row * n + col] for row in row_order for col in col_order)
    return world, prices, relabeled


def scoped_inspect(graph, scope, planner, limit):
    world, prices, hidden = scope
    n = graph.rows
    row_rank = sorted(range(n), key=lambda r: sum(prices[r * n:(r + 1) * n]))
    col_rank = sorted(range(n), key=lambda c: sum(prices[r * n + c] for r in range(n)))
    fields = tuple(r * n + c for r in row_rank for c in col_rank)
    if tuple(prices[i] for i in fields) != graph.prices:
        raise AssertionError('observable role matching does not recover the problem')
    return graph.inspect(world, planner, limit, lambda edge: hidden[fields[edge]])


def deck(graph, seed, regime, donor_count, held_count):
    rng = Random(seed)
    weights_a = tuple(1 + 9 * (table[0] == 2) + 5 * (table[4] == 2) for table in graph.worlds)
    weights_b = tuple(1 + 13 * (table[0] == 0) + 12 * (table[1] == 2) for table in graph.worlds)
    uniform = (1,) * len(graph.worlds)
    revealed = []
    for phase in range(donor_count + held_count):
        held = phase - donor_count
        if regime == 'unstructured':
            source = uniform
        elif (regime == 'shift' and held >= 0) or (regime == 'drift' and held >= held_count // 2):
            source = weights_b
        else:
            source = weights_a
        reality = rng.choices(range(len(source)), weights=source)[0]
        revealed.append(anonymous_scope(graph, reality, rng))
    return tuple(revealed[:donor_count]), tuple(revealed[donor_count:])


def execute(spec, donors, held, policy):
    rows, cols, bounds, prices = spec
    graph = Table(rows, cols, bounds, prices)
    guarantee, _ = graph.guaranteed(graph.initial)
    forest = tuple(sorted(forest_complement(3, 3, prices, graph.choices(graph.initial)), key=prices.__getitem__))
    uniform = ExpectedPlanner(graph, (1,) * len(graph.worlds))
    donor_cost = 0
    history = deque(maxlen=48)
    for scope in donors:
        price, _, resolved = scoped_inspect(graph, scope, uniform.choose, guarantee)
        donor_cost += price
        history.append(resolved)
    costs, queries = [], []
    for step, scope in enumerate(held):
        if policy == 'forest':
            def choose(state):
                return next(edge for edge in forest if edge in graph.choices(state))

            limit = None
        elif policy == 'uniform':
            choose, limit = uniform.choose, guarantee
        else:
            if step % 8 == 0:
                counts = Counter(history)
                agent = ExpectedPlanner(graph, tuple(1 + counts[i] for i in range(len(graph.worlds))),
                                        shallow=policy == 'learned_one_step',
                                        constrained=policy != 'empirical_unrestricted')
            choose = agent.choose
            limit = None if policy == 'empirical_unrestricted' else guarantee
        cost, calls, resolved = scoped_inspect(graph, scope, choose, limit)
        costs.append(cost)
        queries.append(calls)
        history.append(resolved)
    return {'donor_units': donor_cost, 'held_units': sum(costs), 'held_queries': sum(queries),
            'max_held_units': max(costs), 'guarantee': guarantee, 'forest_guarantee': sum(prices[e] for e in forest)}


def verify_analytic():
    graph = Table((1,) * 3, (1,) * 3, (1,) * 9, (1,) * 9)
    assert len(graph.worlds) == 6
    assert graph.guaranteed(graph.initial)[0] == 3
    assert len(forest_complement(3, 3, (1,) * 9, range(9))) == 4
    equal = ExpectedPlanner(graph, (1,) * 6)
    costs = [graph.inspect(world, equal.choose, 3)[0] for world in range(6)]
    if max(costs) != 3:
        raise AssertionError(costs)
    return costs


def benchmark(held_count, repeats, seeds):
    prices = (2, 2, 3, 2, 3, 3, 3, 3, 4)
    spec = ((2, 2, 2), (2, 2, 2), (2,) * 9, prices)
    graph = Table(*spec)
    arms = ('forest', 'uniform', 'empirical_optimal', 'empirical_unrestricted', 'learned_one_step')
    report = {'worlds': len(graph.worlds), 'permutation_costs': verify_analytic(), 'cases': []}
    for regime in ('aligned', 'shift', 'drift', 'unstructured'):
        for seed in seeds:
            donors, held = deck(graph, seed, regime, 48, held_count)
            counts = {}
            clocks = {arm: [] for arm in arms}
            rng = Random(seed + 1)
            for _ in range(repeats):
                order = list(arms)
                rng.shuffle(order)
                for arm in order:
                    start = perf_counter_ns()
                    graded = execute(spec, donors, held, arm)
                    elapsed = perf_counter_ns() - start
                    if counts.setdefault(arm, graded) != graded:
                        raise AssertionError('paired outcomes changed')
                    clocks[arm].append(elapsed)
            report['cases'].append({'regime': regime, 'seed': seed, 'costs': counts,
                                    'median_ns': {arm: median(values) for arm, values in clocks.items()},
                                    'paired_ns': clocks})
    return report


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--held', type=int, default=192)
    cli.add_argument('--repeats', type=int, default=7)
    cli.add_argument('--seeds', type=int, nargs='+', default=(145291, 145333, 145349, 145361))
    opt = cli.parse_args()
    if min(opt.held, opt.repeats) < 1:
        cli.error('held and repeats must be positive')
    print(json.dumps(benchmark(opt.held, opt.repeats, opt.seeds), indent=2))
