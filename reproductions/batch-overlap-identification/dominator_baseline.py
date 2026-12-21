"""Conventional directed strong bridges via forward and reverse dominators."""


def _components(forward, reverse):
    """Iterative Kosaraju partition, including isolated vertices."""
    seen = set()
    finish = []
    for start in range(len(forward)):
        if start in seen:
            continue
        seen.add(start)
        stack = [(start, iter(forward[start]))]
        while stack:
            vertex, children = stack[-1]
            child = next(children, None)
            if child is None:
                finish.append(vertex)
                stack.pop()
            elif child not in seen:
                seen.add(child)
                stack.append((child, iter(forward[child])))

    labels = [-1] * len(forward)
    components = []
    for start in reversed(finish):
        if labels[start] >= 0:
            continue
        label = len(components)
        vertices = [start]
        labels[start] = label
        for vertex in vertices:
            for parent in reverse[vertex]:
                if labels[parent] == -1:
                    labels[parent] = label
                    vertices.append(parent)
        components.append(vertices)
    return labels, components


def _immediate_dominators(dfs_parents, predecessors):
    """Lengauer–Tarjan with simple link and iterative path compression.

    The input uses depth-first preorder numbers 1 through n. Immediate
    dominators are returned as preorder numbers, with 0 for the root.
    """
    n = len(predecessors) - 1
    semi = list(range(n + 1))
    label = list(range(n + 1))
    ancestor = [0] * (n + 1)
    immediate = [0] * (n + 1)
    waiting = [[] for _ in range(n + 1)]

    def evaluate(vertex):
        cursor = vertex
        compression = []
        while ancestor[ancestor[cursor]]:
            compression.append(cursor)
            cursor = ancestor[cursor]
        for child in reversed(compression):
            upper = ancestor[child]
            if semi[label[upper]] < semi[label[child]]:
                label[child] = label[upper]
            ancestor[child] = ancestor[upper]
        return label[vertex]

    for vertex in range(n, 1, -1):
        for predecessor in predecessors[vertex]:
            semi[vertex] = min(semi[vertex], semi[evaluate(predecessor)])
        waiting[semi[vertex]].append(vertex)
        parent = dfs_parents[vertex]
        ancestor[vertex] = parent
        for pending in waiting[parent]:
            improved = evaluate(pending)
            immediate[pending] = improved if semi[improved] < semi[pending] else parent
        waiting[parent].clear()

    for vertex in range(2, n + 1):
        if immediate[vertex] != semi[vertex]:
            immediate[vertex] = immediate[immediate[vertex]]
    return immediate


def _flow_bridges(vertices, arcs):
    """Return arcs whose removal makes some vertex unreachable from the root."""
    forward = {vertex: [] for vertex in vertices}
    for tail, head, _ in arcs:
        forward[tail].append(head)
    start = vertices[0]
    preorder = {start: 1}
    parent = [0, 0]
    stack = [(start, iter(forward[start]))]
    while stack:
        vertex, children = stack[-1]
        child = next(children, None)
        if child is None:
            stack.pop()
        elif child not in preorder:
            preorder[child] = len(preorder) + 1
            parent.append(preorder[vertex])
            stack.append((child, iter(forward[child])))

    n = len(vertices)
    if len(preorder) != n:
        raise ValueError("flow graph is not reachable from its root")
    numbered_arcs = [(preorder[tail], preorder[head], edge_id) for tail, head, edge_id in arcs]
    predecessors = [[] for _ in parent]
    for tail, head, _ in numbered_arcs:
        predecessors[head].append(tail)
    immediate = _immediate_dominators(parent, predecessors)

    children = [[] for _ in parent]
    for vertex in range(2, n + 1):
        children[immediate[vertex]].append(vertex)
    entry = [0] * (n + 1)
    exit_ = [0] * (n + 1)
    clock = 1
    entry[1] = clock
    stack = [(1, iter(children[1]))]
    while stack:
        vertex, descendants = stack[-1]
        child = next(descendants, None)
        if child is None:
            exit_[vertex] = clock
            stack.pop()
        else:
            clock += 1
            entry[child] = clock
            stack.append((child, iter(children[child])))

    unique = [-1] * (n + 1)
    for tail, head, edge_id in numbered_arcs:
        if not entry[head] <= entry[tail] <= exit_[head]:
            unique[head] = edge_id if unique[head] == -1 else -2
    return {edge_id for edge_id in unique if edge_id >= 0}


def strong_bridge_mask(vertex_count, edges, bounds, anchor):
    """Whole singleton mask for a feasible anchor, using directed bridges."""
    if not len(edges) == len(bounds) == len(anchor):
        raise ValueError("one bound and one anchor count per edge required")
    forward = [[] for _ in range(vertex_count)]
    reverse = [[] for _ in range(vertex_count)]
    arcs = []
    for index, ((tail, head), (lo, hi), value) in enumerate(zip(edges, bounds, anchor)):
        if not 0 <= tail < vertex_count or not 0 <= head < vertex_count or tail == head:
            raise ValueError("expected valid distinct edge endpoints")
        if not 0 <= lo <= value <= hi:
            raise ValueError("infeasible anchor for cell limits")
        if value < hi:
            arcs.append((tail, head, 2 * index))
        if value > lo:
            arcs.append((head, tail, 2 * index + 1))
    for tail, head, _ in arcs:
        forward[tail].append(head)
        reverse[head].append(tail)

    labels, components = _components(forward, reverse)
    needs_bridges = {labels[tail]
                     for (tail, _), (lo, hi), value in zip(edges, bounds, anchor) if lo < value < hi}
    component_arcs = {label: [] for label in needs_bridges}
    for tail, head, edge_id in arcs:
        label = labels[tail]
        if label == labels[head] and label in component_arcs:
            component_arcs[label].append((tail, head, edge_id))
    bridges = set()
    for label, within in component_arcs.items():
        vertices = components[label]
        bridges.update(_flow_bridges(vertices, within))
        bridges.update(_flow_bridges(vertices, [(head, tail, edge_id) for tail, head, edge_id in within]))

    return tuple(
        lo == hi or labels[tail] != labels[head] or
        (lo < value < hi and 2 * index in bridges and 2 * index + 1 in bridges)
        for index, ((tail, head), (lo, hi), value) in enumerate(zip(edges, bounds, anchor))
    )
