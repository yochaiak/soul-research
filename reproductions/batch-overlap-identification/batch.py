"""Classify every fixed cell of a feasible bounded transportation table."""

from collections import deque
from dataclasses import dataclass


@dataclass(slots=True)
class Residual:
    edges: tuple
    arcs: list
    reverse_arcs: list
    activity: list


def checked_residual(vertex_count, edges, bounds, margins, anchor):
    """Verify a complete feasible witness and make its qualitative residual graph."""
    if vertex_count != len(margins):
        raise ValueError("margin counts do not match support")
    if not len(edges) == len(bounds) == len(anchor):
        raise ValueError("cell counts do not match support")
    if len(set(edges)) != len(edges):
        raise ValueError("duplicate cells")
    observed = [0] * vertex_count
    arcs = [[] for _ in margins]
    reverse_arcs = [[] for _ in margins]
    activity = []
    for index, ((tail, head), (lo, hi), value) in enumerate(zip(edges, bounds, anchor, strict=True)):
        if not 0 <= tail < vertex_count or not 0 <= head < vertex_count or tail == head:
            raise ValueError("invalid edge endpoints")
        if any(type(number) is not int for number in (lo, hi, value)) or not 0 <= lo <= value <= hi:
            raise ValueError("invalid bounded integral witness")
        observed[tail] += value
        observed[head] -= value
        can_raise = value < hi
        can_lower = value > lo
        activity.append((can_raise, can_lower))
        if can_raise:
            arcs[tail].append((head, index))
            reverse_arcs[head].append((tail, index))
        if can_lower:
            arcs[head].append((tail, index))
            reverse_arcs[tail].append((head, index))
    if any(type(total) is not int for total in margins) or tuple(observed) != tuple(margins):
        raise ValueError("witness violates current margins")
    return Residual(tuple(edges), arcs, reverse_arcs, activity)


def strong_components(graph):
    """Iterative Kosaraju traversal in a directed residual graph."""
    seen = [False] * len(graph.arcs)
    order = []
    for vertex, adjacency in enumerate(graph.arcs):
        if seen[vertex]:
            continue
        seen[vertex] = True
        stack = [(vertex, iter(adjacency))]
        while stack:
            current, neighbors = stack[-1]
            next_arc = next(neighbors, None)
            if next_arc is None:
                order.append(current)
                stack.pop()
                continue
            neighbor, _ = next_arc
            if not seen[neighbor]:
                seen[neighbor] = True
                stack.append((neighbor, iter(graph.arcs[neighbor])))

    components = [-1] * len(seen)
    for vertex in reversed(order):
        if components[vertex] != -1:
            continue
        components[vertex] = vertex
        pending = [vertex]
        while pending:
            current = pending.pop()
            for neighbor, _ in graph.reverse_arcs[current]:
                if components[neighbor] == -1:
                    components[neighbor] = vertex
                    pending.append(neighbor)
    return components


def internal_bridges(graph, components):
    """Undirected bridges after discarding edges across residual SCCs."""
    undirected = [[] for _ in graph.arcs]
    for index, (tail, head) in enumerate(graph.edges):
        if components[tail] != components[head] or not any(graph.activity[index]):
            continue
        undirected[tail].append((head, index))
        undirected[head].append((tail, index))

    discovered = [-1] * len(undirected)
    low = [-1] * len(undirected)
    bridges = set()
    clock = 0
    for vertex, adjacency in enumerate(undirected):
        if discovered[vertex] != -1:
            continue
        discovered[vertex] = low[vertex] = clock
        clock += 1
        stack = [(vertex, -1, iter(adjacency))]
        while stack:
            current, parent_edge, neighbors = stack[-1]
            next_edge = next(neighbors, None)
            if next_edge is None:
                stack.pop()
                if stack:
                    parent = stack[-1][0]
                    low[parent] = min(low[parent], low[current])
                    if low[current] > discovered[parent]:
                        bridges.add(parent_edge)
                continue
            neighbor, edge_id = next_edge
            if edge_id == parent_edge:
                continue
            if discovered[neighbor] != -1:
                low[current] = min(low[current], discovered[neighbor])
                continue
            discovered[neighbor] = low[neighbor] = clock
            clock += 1
            stack.append((neighbor, edge_id, iter(undirected[neighbor])))
    return bridges


def fixed_mask(graph):
    """One SCC traversal and one undirected bridge traversal for all cells."""
    components = strong_components(graph)
    bridges = internal_bridges(graph, components)
    return tuple(
        not (raises or lowers)
        or components[tail] != components[head]
        or (raises and lowers and index in bridges)
        for index, ((tail, head), (raises, lowers)) in enumerate(zip(graph.edges, graph.activity, strict=True))
    )


def reachable_without_cell(graph, start, end, omitted, components):
    """Find a directed alternative to one cell within its own SCC."""
    seen = {start}
    pending = deque((start,))
    component = components[start]
    while pending:
        source = pending.popleft()
        for neighbor, edge in graph.arcs[source]:
            if edge == omitted or components[neighbor] != component or neighbor in seen:
                continue
            if neighbor == end:
                return True
            seen.add(neighbor)
            pending.append(neighbor)
    return False


def conventional_mask(graph, global_bridge_shortcut=True):
    """Exact per-cell path search with shared SCCs and optional weak-bridge pruning."""
    components = strong_components(graph)
    weak_bridges = internal_bridges(graph, [0] * len(graph.arcs)) if global_bridge_shortcut else set()
    output = []
    for index, ((tail, head), (raises, lowers)) in enumerate(zip(graph.edges, graph.activity, strict=True)):
        if not (raises or lowers) or components[tail] != components[head] or index in weak_bridges:
            output.append(True)
            continue
        # A single directed arc in an SCC already has an alternate return path.
        if raises != lowers:
            output.append(False)
            continue
        can_move = reachable_without_cell(graph, head, tail, index, components) or reachable_without_cell(
            graph, tail, head, index, components,
        )
        output.append(not can_move)
    return tuple(output)
