"""Plan feasible synthetic-anchor transfers using signed margin changes."""

from collections import deque
from collections.abc import Mapping


class InteriorForest:
    """Retain one route through each component of initially interior cells."""

    def __init__(self, vertex_count, edges, bounds, anchor):
        if type(vertex_count) is not int or vertex_count < 0:
            raise ValueError("expected a nonnegative vertex count")
        if not len(edges) == len(bounds) == len(anchor):
            raise ValueError("one bound and one anchor value per cell required")
        adjacency = [[] for _ in range(vertex_count)]
        for index, ((tail, head), (lo, hi), value) in enumerate(zip(edges, bounds, anchor)):
            if (type(tail) is not int or type(head) is not int or not 0 <= tail < vertex_count
                    or not 0 <= head < vertex_count or tail == head):
                raise ValueError("expected valid distinct edge endpoints")
            if not all(type(number) is int for number in (lo, hi, value)) or not 0 <= lo <= value <= hi:
                raise ValueError("expected a feasible integral anchor")
            if lo < value < hi:
                adjacency[tail].append((head, index, -1))
                adjacency[head].append((tail, index, 1))
        self._set_routes(adjacency, len(edges))

    def _set_routes(self, adjacency, cell_count):
        vertex_count = len(adjacency)
        root = [-1] * vertex_count
        parent = [-1] * vertex_count
        depth = [0] * vertex_count
        parent_edge = [None] * vertex_count
        for start in range(vertex_count):
            if root[start] >= 0:
                continue
            root[start] = start
            pending = [start]
            for vertex in pending:
                for child, edge, upward in adjacency[vertex]:
                    if root[child] >= 0:
                        continue
                    root[child] = start
                    parent[child] = vertex
                    depth[child] = depth[vertex] + 1
                    parent_edge[child] = (edge, upward)
                    pending.append(child)

        self.cell_count = cell_count
        self.root = tuple(root)
        self.parent = tuple(parent)
        self.depth = tuple(depth)
        self.parent_edge = tuple(parent_edge)

    def plan(self, bounds, anchor, margin_changes):
        """Return a sparse, atomic proposed patch from the current valid receipt.

        The caller supplies the complete authoritative signed margin delta and
        independently verifies current topology, bounds, permission and receipt.
        Both old and new values of every touched cell must stay interior.
        """
        if not len(bounds) == len(anchor) == self.cell_count:
            raise ValueError("receipt shape changed")
        items = margin_changes.items() if isinstance(margin_changes, Mapping) else margin_changes
        by_vertex = {}
        for vertex, amount in items:
            if type(vertex) is not int or not 0 <= vertex < len(self.root) or type(amount) is not int:
                raise ValueError("invalid signed margin change")
            by_vertex[vertex] = by_vertex.get(vertex, 0) + amount

        flows = {}
        for vertex, amount in sorted(by_vertex.items()):
            if amount:
                inbound, outbound = flows.setdefault(self.root[vertex], (deque(), deque()))
                if amount > 0:
                    outbound.append((vertex, amount))
                else:
                    inbound.append((vertex, -amount))

        transfer = {}
        for inbound, outbound in flows.values():
            if sum(amount for _, amount in inbound) != sum(amount for _, amount in outbound):
                raise ValueError("signed margin change escapes its interior component")
            while outbound:
                source, supplied = outbound.popleft()
                sink, demanded = inbound.popleft()
                amount = min(supplied, demanded)
                if supplied > amount:
                    outbound.appendleft((source, supplied - amount))
                if demanded > amount:
                    inbound.appendleft((sink, demanded - amount))

                while source != sink:
                    if self.depth[source] >= self.depth[sink]:
                        edge, upward = self.parent_edge[source]
                        transfer[edge] = transfer.get(edge, 0) + upward * amount
                        source = self.parent[source]
                    else:
                        edge, upward = self.parent_edge[sink]
                        transfer[edge] = transfer.get(edge, 0) - upward * amount
                        sink = self.parent[sink]

        patch = []
        for edge, delta in transfer.items():
            if delta:
                lo, hi = bounds[edge]
                previous = anchor[edge]
                current = previous + delta
                if (any(type(number) is not int for number in (lo, hi, previous))
                        or not lo < previous < hi or not lo < current < hi):
                    raise ValueError("interior route touches a cell limit")
                patch.append((edge, lo, hi, current))
        return tuple(patch)
