"""Finite interaction-program grammar and matched complete-cost prefix search."""

from collections import Counter
from dataclasses import dataclass
from functools import cache
from itertools import product

import wire


Expression = int | tuple[int, "Expression", "Expression"]
ADD, SUB, MUL64 = range(3)
LEAVES = tuple(range(4))
MAX_PREFIX_ROWS = 512
I32_MIN = -(1 << 31)
I32_MAX = (1 << 31) - 1
ENTROPY_SCALE = 256
BYTE_UNITS = 8 * ENTROPY_SCALE
MODEL_HEADER_BYTES = 3
NODE_BYTES = 3


@dataclass(frozen=True)
class Candidate:
    root: Expression
    depth: int
    node_mask: int
    residual_units: tuple[int, int]
    residual_bytes: tuple[int, int]


@dataclass(frozen=True)
class PreparationWork:
    prefix_rows: int
    grammar_roots: int
    evaluated_roots: int
    rejected_roots: int
    node_applications: int
    residual_values: int
    residual_bytes: int


@dataclass(frozen=True)
class Prepared:
    rows: tuple[tuple[int, int, int, int], ...]
    candidates: tuple[Candidate, ...]
    work: PreparationWork


@dataclass(frozen=True)
class Nomination:
    root: Expression
    score_units: int
    partner: Expression | None


@dataclass(frozen=True)
class Ranking:
    method: str
    max_depth: int
    share: bool
    c: tuple[Nomination, ...]
    d: tuple[Nomination, ...]
    pair_evaluations: int


@dataclass(frozen=True)
class SelectionWork:
    c_candidates: int
    d_candidates: int
    frame_encodes: int
    pair_evaluations: int
    node_applications: int
    residual_values: int
    residual_bytes: int


@dataclass(frozen=True)
class Selection:
    c_root: Expression
    d_root: Expression
    model: wire.Graph
    model_bytes: int
    residual_frame_bytes: tuple[int, int]
    total_bytes: int
    node_count: int
    work: SelectionWork


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def expr_key(expression):
    if type(expression) is int:
        return (expression,)
    op, left, right = expression
    return (4 + op, expr_key(left), expr_key(right))


def _node(op, left, right):
    if op != SUB and expr_key(left) > expr_key(right):
        left, right = right, left
    return op, left, right


@cache
def grammar(max_depth=2):
    """All canonical roots under the registered expression and depth limits."""
    _require(type(max_depth) is int and 0 <= max_depth <= 2, "invalid expression depth limit")
    if max_depth == 0:
        return LEAVES
    first = {_node(op, left, right) for op, left, right in product(range(3), LEAVES, LEAVES)}
    roots = set(LEAVES) | first
    if max_depth == 2:
        for op, branch, leaf in product(range(3), first, LEAVES):
            roots.add(_node(op, branch, leaf))
            if op == SUB:
                roots.add(_node(op, leaf, branch))
    return tuple(sorted(roots, key=expr_key))


@cache
def _directory():
    roots = grammar()
    first = frozenset(grammar(1))
    masks = {root: (0 if type(root) is int else 1 << i) for i, root in enumerate(roots)}
    return tuple((root, 0, 0) if root in LEAVES else
                 (root, 1 if root in first else 2, masks[root] | masks[root[1]] | masks[root[2]])
                 for root in roots)


def compile_pair(c_root, d_root, *, share=True):
    _require(c_root in grammar() and d_root in grammar(), "root outside the expression grammar")
    nodes = []
    refs = {}

    def emit(expression):
        if type(expression) is int:
            return expression
        if expression not in refs:
            op, left, right = expression
            record = (op, emit(left), emit(right))
            refs[expression] = len(LEAVES) + len(nodes)
            nodes.append(record)
        return refs[expression]

    c_ref = emit(c_root)
    if not share:
        refs.clear()
    d_ref = emit(d_root)
    return wire.Graph(tuple(nodes), c_ref, d_ref)


def apply(op, left, right):
    if op == ADD:
        value = left + right
    elif op == SUB:
        value = left - right
    elif op == MUL64:
        value = (left * right) // 64
    else:
        raise ValueError("unknown interaction operation")
    return max(I32_MIN, min(I32_MAX, value))


def _snapshot(rows):
    _require(isinstance(rows, (list, tuple)) and 1 <= len(rows) <= MAX_PREFIX_ROWS,
             "expected at most 512 nonempty training rows")
    _require(all(isinstance(row, (list, tuple)) and len(row) == 4 and
                 all(type(value) is int and I32_MIN <= value <= I32_MAX for value in row) for row in rows),
             "expected four signed i32 values in every training row")
    return tuple(map(tuple, rows))


def _columns(rows):
    a, b, c, d = zip(*rows, strict=True)
    return {0: a, 1: b, 2: (0, *a[:-1]), 3: (0, *b[:-1])}, (c, d)


def _forecast(root, vectors, evaluated):
    if root in vectors:
        return vectors[root]
    op, left, right = root
    a = _forecast(left, vectors, evaluated)
    b = _forecast(right, vectors, evaluated)
    values = tuple(apply(op, x, y) for x, y in zip(a, b, strict=True))
    evaluated.add(root)
    # Only the 36 reusable first-level predictions persist between roots.
    if type(left) is int and type(right) is int:
        vectors[root] = values
    return values


def _residual(target, prediction):
    return b"".join(wire.encode_integer(value - predicted)
                    for value, predicted in zip(target, prediction, strict=True))


def _log_units(n):
    return (n ** ENTROPY_SCALE).bit_length() - 1


def _proxy(data, log):
    return len(data) * log(len(data)) - sum(count * log(count) for count in Counter(data).values())


def prepare(prefix_rows):
    """Use the same checked primitive forecasts and empirical bytes for every arm."""
    rows = _snapshot(prefix_rows)
    vectors, targets = _columns(rows)
    evaluated = set()
    log = cache(_log_units)
    candidates = []
    byte_total = 0
    for root, depth, mask in _directory():
        forecast = _forecast(root, vectors, evaluated)
        c, d = (_residual(target, forecast) for target in targets)
        candidates.append(Candidate(root, depth, mask, (_proxy(c, log), _proxy(d, log)), (len(c), len(d))))
        byte_total += len(c) + len(d)
    count = len(candidates)
    work = PreparationWork(len(rows), count, count, 0, len(evaluated) * len(rows), 2 * count * len(rows), byte_total)
    return Prepared(rows, tuple(candidates), work)


def _eligible(prepared, max_depth):
    _require(type(max_depth) is int and 0 <= max_depth <= 2, "invalid expression depth limit")
    return tuple(c for c in prepared.candidates if c.depth <= max_depth)


def _graph_bytes(nodes):
    return MODEL_HEADER_BYTES + NODE_BYTES * nodes


def _pair_nodes(c, d, share):
    if share:
        return (c.node_mask | d.node_mask).bit_count()
    return c.node_mask.bit_count() + d.node_mask.bit_count()


def rank(prepared, *, method, max_depth=2, share=True):
    """Project one marginal or complete joint proxy order for each target."""
    _require(method in ("order0", "joint"), "unknown proposal ranking")
    choices = _eligible(prepared, max_depth)
    pair_evaluations = 0
    if method == "order0":
        c_plan, d_plan = (
            tuple(Nomination(candidate.root, candidate.residual_units[target] +
                             BYTE_UNITS * NODE_BYTES * candidate.node_mask.bit_count(), None)
                  for candidate in choices) for target in range(2)
        )
    else:
        c_plan = [None] * len(choices)
        d_plan = [None] * len(choices)
        for ci, c in enumerate(choices):
            for di, d in enumerate(choices):
                value = c.residual_units[0] + d.residual_units[1] + BYTE_UNITS * _graph_bytes(_pair_nodes(c, d, share))
                # Iteration is canonical, so the first tied partner has the lowest key.
                if c_plan[ci] is None or value < c_plan[ci].score_units:
                    c_plan[ci] = Nomination(c.root, value, d.root)
                if d_plan[di] is None or value < d_plan[di].score_units:
                    d_plan[di] = Nomination(d.root, value, c.root)
        pair_evaluations = len(choices) ** 2
    return Ranking(method, max_depth, share,
                   tuple(sorted(c_plan, key=lambda item: (item.score_units, expr_key(item.root)))),
                   tuple(sorted(d_plan, key=lambda item: (item.score_units, expr_key(item.root)))),
                   pair_evaluations)


def _frame_lengths(prepared, choices, c_roots, d_roots):
    vectors, (c_target, d_target) = _columns(prepared.rows)
    targets = c_roots, d_roots
    values = c_target, d_target
    results = {}, {}
    evaluated = set()
    raw_bytes = 0
    for candidate in choices:
        root = candidate.root
        if not (root in c_roots or root in d_roots):
            continue
        forecast = _forecast(root, vectors, evaluated)
        for allowed, target, result in zip(targets, values, results, strict=True):
            if root in allowed:
                residual = _residual(target, forecast)
                result[root] = len(wire.compress_frame(residual))
                raw_bytes += len(residual)
    return (*results, len(evaluated), raw_bytes)


def select(prepared, *, ranking=None, budget=None, max_depth=2, share=True):
    """Score each admitted target frame once and minimize the paid pair cost."""
    choices = _eligible(prepared, max_depth)
    if ranking is None:
        _require(budget is None, "shortlist budget requires a measured ranking")
        c_roots = d_roots = frozenset(candidate.root for candidate in choices)
    else:
        _require(ranking.max_depth == max_depth and ranking.share == share, "ranking and exact search settings differ")
        _require(type(budget) is int and 1 <= budget <= len(choices), "invalid exact shortlist bound")
        c_roots = frozenset(row.root for row in ranking.c[:budget])
        d_roots = frozenset(row.root for row in ranking.d[:budget])
        _require(len(c_roots) == len(d_roots) == budget, "incomplete or duplicate shortlist roots")
    c_sizes, d_sizes, node_evaluations, residual_bytes = _frame_lengths(prepared, choices, c_roots, d_roots)
    c_set = [(i, candidate) for i, candidate in enumerate(choices) if candidate.root in c_roots]
    d_set = [(i, candidate) for i, candidate in enumerate(choices) if candidate.root in d_roots]
    _require(len(c_set) == len(c_roots) and len(d_set) == len(d_roots), "shortlist root outside the search pool")
    winner = None
    for ci, c in c_set:
        c_size = c_sizes[c.root]
        for di, d in d_set:
            nodes = _pair_nodes(c, d, share)
            pair = (c_size + d_sizes[d.root] + _graph_bytes(nodes), nodes, ci, di)
            if winner is None or pair < winner:
                winner = pair
    total, nodes, ci, di = winner
    c_root, d_root = choices[ci].root, choices[di].root
    graph = compile_pair(c_root, d_root, share=share)
    model_bytes = wire.model_cost(graph, shared=share)
    _require(len(graph.nodes) == nodes and model_bytes == _graph_bytes(nodes), "compiled graph differs from paid count")
    frames = len(c_set) + len(d_set)
    rows = len(prepared.rows)
    work = SelectionWork(len(c_set), len(d_set), frames, len(c_set) * len(d_set),
                         node_evaluations * rows, frames * rows, residual_bytes)
    return Selection(c_root, d_root, graph, model_bytes, (c_sizes[c_root], d_sizes[d_root]), total, nodes, work)
