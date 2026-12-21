"""Reuse checked integer margin repairs as exact sparse linear operators."""

from collections import OrderedDict, deque
from functools import reduce
from math import gcd


def add_scaled(target, values, scale):
    for index, value in values.items():
        updated = target.get(index, 0) + scale * value
        if updated:
            target[index] = updated
        else:
            target.pop(index, None)


def primitive_key(margins):
    if not margins:
        return (), 1
    coordinates = sorted(margins.items())
    scale = reduce(gcd, (abs(value) for _, value in coordinates))
    if coordinates[0][1] < 0:
        scale = -scale
    return tuple((vertex, amount // scale) for vertex, amount in coordinates), scale


def against_current(bounds, anchor, patch):
    changes = []
    for edge, amount in patch.items():
        low, high = bounds[edge]
        prior = anchor[edge]
        value = prior + amount
        if not low < prior < high or not low < value < high:
            raise ValueError('retained operator would change residual activity')
        if amount:
            changes.append((edge, low, high, value))
    return tuple(changes)


class EchelonRepairs:
    """Build a bounded exact integer basis from previous verified repairs."""

    def __init__(self, edges, limit=32, term_limit=1024):
        self.vectors = []
        self.limit = limit
        self.term_limit = term_limit
        self.terms = 0

    def eliminate(self, remainder, patch, direction):
        for pivot, pattern, operation in self.vectors:
            coefficient = remainder.get(pivot, 0)
            if coefficient:
                add_scaled(remainder, pattern, -coefficient)
                add_scaled(patch, operation, direction * coefficient)

    def observe(self, margins, repair):
        if not margins or len(self.vectors) >= self.limit:
            return
        remainder, residual = dict(margins), dict(repair)
        self.eliminate(remainder, residual, -1)
        if not remainder:
            return
        common = reduce(gcd, (abs(value) for value in (*remainder.values(), *residual.values())))
        if common > 1:
            remainder = {index: value // common for index, value in remainder.items()}
            residual = {edge: value // common for edge, value in residual.items()}
        pivot = next((vertex for vertex, value in remainder.items() if abs(value) == 1), None)
        if pivot is None or self.terms + len(remainder) + len(residual) > self.term_limit:
            return
        if remainder[pivot] < 0:
            remainder = {vertex: -value for vertex, value in remainder.items()}
            residual = {edge: -value for edge, value in residual.items()}
        self.terms += len(remainder) + len(residual)
        self.vectors.append((pivot, remainder, residual))

    def plan(self, bounds, anchor, margins):
        remainder, patch = dict(margins), {}
        self.eliminate(remainder, patch, 1)
        if remainder:
            raise ValueError('new margin change is outside the retained integer basis')
        return against_current(bounds, anchor, patch)


class BoundedMemo:
    """Common storage budget for ordinary normalized and endpoint-route caches."""

    def __init__(self, edges, limit=32, term_limit=1024):
        self.edges = edges
        self.records = OrderedDict()
        self.limit = limit
        self.term_limit = term_limit
        self.terms = 0

    def remember(self, key, patch):
        needed = len(key) + len(patch)
        if needed > self.term_limit:
            return
        prior = self.records.pop(key, None)
        if prior is not None:
            self.terms -= len(prior) + len(key)
        while self.records and (len(self.records) >= self.limit or self.terms + needed > self.term_limit):
            old_key, operation = self.records.popitem(last=False)
            self.terms -= len(old_key) + len(operation)
        self.records[key] = patch
        self.terms += needed


class NormalizedMemo(BoundedMemo):
    """Conventional reuse for the same signed margin pattern up to magnitude."""

    def observe(self, margins, repair):
        key, scale = primitive_key(margins)
        if key and all(value % scale == 0 for value in repair.values()):
            self.remember(key, {edge: value // scale for edge, value in repair.items()})

    def plan(self, bounds, anchor, margins):
        if not margins:
            return ()
        key, scale = primitive_key(margins)
        operation = self.records.get(key)
        if operation is None:
            raise ValueError('absent from normalized cache')
        self.records.move_to_end(key)
        return against_current(bounds, anchor, {edge: scale * value for edge, value in operation.items()})


class PairRouteMemo(BoundedMemo):
    """Conventional composition of source-to-sink paths learned from repairs."""

    def observe(self, margins, repair):
        remaining = {edge: abs(value) for edge, value in repair.items()}
        outgoing = {}
        for edge, value in repair.items():
            u, v = self.edges[edge]
            sign = 1 if value > 0 else -1
            source, dest = (u, v) if sign == 1 else (v, u)
            outgoing.setdefault(source, []).append((dest, edge, sign))
        demand = {v: -value for v, value in margins.items() if value < 0}
        for source, available in sorted(margins.items()):
            while available > 0:
                paths = {source: None}
                queue = deque((source,))
                end = None
                while queue and end is None:
                    u = queue.popleft()
                    for v, edge, sign in outgoing.get(u, ()):
                        if v in paths or remaining[edge] == 0:
                            continue
                        paths[v] = u, edge, sign
                        if demand.get(v, 0):
                            end = v
                            break
                        queue.append(v)
                if end is None:
                    raise AssertionError('verified repair has no decomposition for its reported margins')
                operation = {}
                node, amount = end, min(available, demand[end])
                while node != source:
                    node, edge, sign = paths[node]
                    operation[edge] = sign
                    amount = min(amount, remaining[edge])
                for edge in operation:
                    remaining[edge] -= amount
                available -= amount
                demand[end] -= amount
                if source < end:
                    self.remember((source, end), operation)
                else:
                    self.remember((end, source), {edge: -value for edge, value in operation.items()})

    def plan(self, bounds, anchor, margins):
        if not margins:
            return ()
        residual = dict(margins)
        candidates = []
        for (u, v), operation in self.records.items():
            left, right = residual.get(u, 0), residual.get(v, 0)
            if left * right < 0:
                candidates.append((len(operation), (u, v), operation))
        patch = {}
        for _, (u, v), operation in sorted(candidates, key=lambda entry: entry[0]):
            left, right = residual[u], residual[v]
            amount = min(abs(left), abs(right)) * (1 if left > 0 else -1)
            if left * right >= 0:
                continue
            residual[u] -= amount
            residual[v] += amount
            add_scaled(patch, operation, amount)
            self.records.move_to_end((u, v))
        if any(residual.values()):
            raise ValueError('retained endpoint routes do not cover the margin request')
        return against_current(bounds, anchor, patch)
