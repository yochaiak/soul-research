"""Conventional warm transport over every retained interior cell."""

from collections import deque


class WarmRepair:
    """Cache two directional incidences per interior cell of a verified support.

    The caller must retain the interior support and provide a current verified
    witness. Rebuild after activity changes. Planning reads residual capacity
    on demand and leaves the input receipts and cache unchanged.
    """

    def __init__(self, vertex_count, edges, bounds, anchor):
        if type(vertex_count) is not int or vertex_count < 0:
            raise ValueError("invalid vertex count")
        edges = tuple(edges)
        if not len(edges) == len(bounds) == len(anchor):
            raise ValueError("inconsistent receipt lengths")
        self.vertex_count = vertex_count
        self.cell_count = len(edges)
        self.adjacency = [[] for _ in range(vertex_count)]
        seen = set()
        for index, ((tail, head), (lo, hi), value) in enumerate(zip(edges, bounds, anchor, strict=True)):
            if (type(tail) is not int or type(head) is not int
                    or not 0 <= tail < vertex_count or not 0 <= head < vertex_count
                    or tail == head or (tail, head) in seen):
                raise ValueError("invalid or duplicate cell endpoints")
            if any(type(number) is not int for number in (lo, hi, value)) or not 0 <= lo <= value <= hi:
                raise ValueError("invalid bounded witness")
            seen.add((tail, head))
            if lo < value < hi:
                self.adjacency[tail].append((head, index, 1))
                self.adjacency[head].append((tail, index, -1))

    def plan(self, bounds, anchor, margin_changes):
        """Return sparse witness edits for exact signed changes or raise ValueError."""
        if not len(bounds) == len(anchor) == self.cell_count:
            raise ValueError("inconsistent current receipt lengths")
        supply = {}
        demand = {}
        for vertex, change in margin_changes.items():
            if (type(vertex) is not int or not 0 <= vertex < self.vertex_count
                    or type(change) is not int):
                raise ValueError("invalid signed margin change")
            if change > 0:
                supply[vertex] = change
            elif change < 0:
                demand[vertex] = -change
        if sum(supply.values()) != sum(demand.values()):
            raise ValueError("signed margin changes must balance")

        snapshots = {}
        deltas = {}
        while supply:
            # Unsent supplies and unfilled demands are the residual arcs of
            # the implicit source and sink. The graph between them is cached.
            predecessors = dict.fromkeys(supply)
            queue = deque(supply)
            sink = None
            while queue and sink is None:
                vertex = queue.popleft()
                for neighbor, index, direction in self.adjacency[vertex]:
                    if neighbor in predecessors:
                        continue
                    snapshot = snapshots.get(index)
                    if snapshot is None:
                        lo, hi = bounds[index]
                        value = anchor[index]
                        if (any(type(number) is not int for number in (lo, hi, value))
                                or not 0 <= lo < value < hi):
                            raise ValueError("interior support changed; rebuild warm repair")
                        snapshot = lo, hi, value
                        snapshots[index] = snapshot
                    lo, hi, initial = snapshot
                    current = initial + deltas.get(index, 0)
                    capacity = hi - current - 1 if direction == 1 else current - lo - 1
                    if capacity > 0:
                        predecessors[neighbor] = vertex, index, direction, capacity
                        if neighbor in demand:
                            sink = neighbor
                            break
                        queue.append(neighbor)
            if sink is None:
                raise ValueError("no margin repair preserving the interior support")

            path = []
            amount = demand[sink]
            vertex = sink
            while predecessors[vertex] is not None:
                vertex, index, direction, capacity = predecessors[vertex]
                amount = min(amount, capacity)
                path.append((index, direction))
            amount = min(amount, supply[vertex])
            for index, direction in path:
                deltas[index] = deltas.get(index, 0) + direction * amount
            supply[vertex] -= amount
            demand[sink] -= amount
            if not supply[vertex]:
                del supply[vertex]
            if not demand[sink]:
                del demand[sink]

        return tuple(
            (index, snapshots[index][0], snapshots[index][1], snapshots[index][2] + delta)
            for index, delta in sorted(deltas.items()) if delta
        )
