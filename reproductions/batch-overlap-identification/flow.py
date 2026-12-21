"""Acquire feasible integer witnesses from bounded transportation receipts."""

from collections import deque
from dataclasses import dataclass
from random import Random


@dataclass(slots=True)
class _Arc:
    head: int
    reverse_slot: int
    capacity: int


def _add_arc(graph, tail, head, capacity):
    slot = len(graph[tail])
    graph[tail].append(_Arc(head, len(graph[head]), capacity))
    graph[head].append(_Arc(tail, slot, 0))
    return slot


def _levels(graph, source):
    levels = [-1] * len(graph)
    levels[source] = 0
    pending = deque([source])
    while pending:
        here = pending.popleft()
        for arc in graph[here]:
            if arc.capacity and levels[arc.head] < 0:
                levels[arc.head] = levels[here] + 1
                pending.append(arc.head)
    return levels


def _augment_level_path(graph, source, sink, levels, cursor, limit):
    here = source
    path = []
    while here != sink:
        outgoing = graph[here]
        while cursor[here] < len(outgoing):
            arc = outgoing[cursor[here]]
            if arc.capacity and levels[arc.head] == levels[here] + 1:
                path.append((here, arc))
                here = arc.head
                break
            cursor[here] += 1
        else:
            if not path:
                return 0
            # A dead end stays dead during this blocking-flow phase. Reverse
            # residual arcs added by augmentation point toward earlier levels.
            levels[here] = -1
            here, _ = path.pop()
            cursor[here] += 1

    amount = min(limit, min(arc.capacity for _, arc in path))
    for _, arc in path:
        arc.capacity -= amount
        graph[arc.head][arc.reverse_slot].capacity += amount
    return amount


def _send_flow(graph, source, sink, required):
    sent = 0
    while sent < required:
        levels = _levels(graph, source)
        if levels[sink] < 0:
            break
        cursor = [0] * len(graph)
        while sent < required:
            amount = _augment_level_path(graph, source, sink, levels, cursor, required - sent)
            if not amount:
                break
            sent += amount
    return sent


def feasible_anchor(vertex_count, edges, bounds, margins) -> tuple[int, ...]:
    """Infer a feasible witness from receipts, without access to actual cells.

    Edges are oriented from row vertices to column vertices. Positive signed
    margins specify row sums, and negative signed margins specify column sums.
    Isolated vertices have a zero margin. The result follows edge input order.
    """
    if type(vertex_count) is not int or vertex_count < 0:
        raise ValueError("invalid vertex count")
    try:
        cells = tuple(tuple(endpoint_pair) for endpoint_pair in edges)
        ranges = tuple(tuple(interval) for interval in bounds)
        residual_margin = list(margins)
    except TypeError as error:
        raise ValueError("edges, bounds and margins must be iterable") from error
    if len(cells) != len(ranges) or len(residual_margin) != vertex_count:
        raise ValueError("inconsistent receipt lengths")
    if any(type(value) is not int for value in residual_margin) or sum(residual_margin) != 0:
        raise ValueError("signed margins must be balanced integers")

    roles = [0] * vertex_count
    seen = set()
    for edge, interval in zip(cells, ranges, strict=True):
        if len(edge) != 2 or len(interval) != 2:
            raise ValueError("a cell needs two vertices and two bounds")
        tail, head = edge
        lower, upper = interval
        if (type(tail) is not int or type(head) is not int
                or not (0 <= tail < vertex_count and 0 <= head < vertex_count)
                or tail == head):
            raise ValueError("invalid cell endpoints")
        if edge in seen or roles[tail] == -1 or roles[head] == 1:
            raise ValueError("support must be simple and consistently oriented")
        if (type(lower) is not int or type(upper) is not int
                or not 0 <= lower <= upper):
            raise ValueError("bounds must be nonnegative integers in order")
        seen.add(edge)
        roles[tail] = 1
        roles[head] = -1
        residual_margin[tail] -= lower
        residual_margin[head] += lower

    if any(
        (role == 0 and amount != 0) or role * amount < 0
        for role, amount in zip(roles, residual_margin, strict=True)
    ):
        raise ValueError("lower bounds or isolates contradict the signed margins")

    source, sink = vertex_count, vertex_count + 1
    graph = [[] for _ in range(vertex_count + 2)]
    arc_slots = []
    for (tail, head), (lower, upper) in zip(cells, ranges, strict=True):
        capacity = upper - lower
        arc_slots.append(_add_arc(graph, tail, head, capacity) if capacity else None)

    required = 0
    for vertex, amount in enumerate(residual_margin):
        if amount > 0:
            _add_arc(graph, source, vertex, amount)
            required += amount
        elif amount < 0:
            _add_arc(graph, vertex, sink, -amount)

    if _send_flow(graph, source, sink, required) != required:
        raise ValueError("no feasible ledger under current margins and bounds")
    return tuple(
        lower if slot is None else upper - graph[tail][slot].capacity
        for (tail, _), (lower, upper), slot in zip(cells, ranges, arc_slots, strict=True)
    )


def scalable_ledger(blocks, seed):
    """Produce signed receipts and sealed scoring counts for two sparse lanes.

    Each lane has a chain of K2,2 blocks. All four cells in a block can move
    together around an alternating cycle. A within-lane bridge or an inter-lane
    cell is fixed by the margins and the inter-lane cells' common sign of slack.
    Multiple inter-lane links create weak cycles that bypass within-lane bridges.
    """
    if type(blocks) is not int or blocks <= 0:
        raise ValueError("block count must be a positive integer")
    rng = Random(seed)
    vertex_count = 8 * blocks + 2
    entries = []

    def add_cell(tail, head, lower_slack, upper_slack):
        actual = rng.randint(1024, 65536)
        entries.append(((tail, head), (actual - lower_slack, actual + upper_slack), actual))

    for lane in range(2):
        start = lane * blocks * 4
        for block in range(blocks):
            row_a, row_b, col_a, col_b = range(start + 4 * block, start + 4 * block + 4)
            for tail, head, delta in (
                (row_a, col_a, 1), (row_a, col_b, -1),
                (row_b, col_a, -1), (row_b, col_b, 1),
            ):
                # A positive circulation remains feasible even with saturation
                # in the other direction. Later blocks can have varied slack.
                add_cell(tail, head, rng.randint(int(delta < 0), 8),
                         rng.randint(int(delta > 0), 8))
            if block + 1 < blocks:
                add_cell(row_b, col_a + 4, rng.randint(1, 8), rng.randint(1, 8))

    for block in range(blocks):
        add_cell(4 * block, 4 * (blocks + block) + 2, 0, rng.randint(1, 8))

    labels = list(range(vertex_count))
    rng.shuffle(labels)
    rng.shuffle(entries)
    margins = [0] * vertex_count
    for index, ((tail, head), interval, actual) in enumerate(entries):
        entries[index] = ((labels[tail], labels[head]), interval, actual)
        margins[labels[tail]] += actual
        margins[labels[head]] -= actual
    edges, bounds, sealed_actual = zip(*entries, strict=True)
    return vertex_count, edges, bounds, tuple(margins), sealed_actual
