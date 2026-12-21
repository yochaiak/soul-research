"""Route margin-only changes through a maximum-reserve spanning forest."""

from forest import InteriorForest


class ReserveWeightedForest(InteriorForest):
    """Maximize the initial symmetric single-path reserve for every pair."""

    def __init__(self, vertex_count, edges, bounds, anchor):
        if type(vertex_count) is not int or vertex_count < 0:
            raise ValueError("expected a nonnegative vertex count")
        if not len(edges) == len(bounds) == len(anchor):
            raise ValueError("one bound and one anchor value per cell required")
        reserves = []
        for index, ((tail, head), (lo, hi), value) in enumerate(zip(edges, bounds, anchor)):
            if (type(tail) is not int or type(head) is not int or not 0 <= tail < vertex_count
                    or not 0 <= head < vertex_count or tail == head):
                raise ValueError("expected valid distinct edge endpoints")
            if not all(type(number) is int for number in (lo, hi, value)) or not 0 <= lo <= value <= hi:
                raise ValueError("expected a feasible integral anchor")
            if lo < value < hi:
                reserves.append((min(value - lo - 1, hi - value - 1), index, tail, head))

        adjacency = [[] for _ in range(vertex_count)]
        representative = list(range(vertex_count))
        size = [1] * vertex_count

        def component(vertex):
            while representative[vertex] != vertex:
                representative[vertex] = representative[representative[vertex]]
                vertex = representative[vertex]
            return vertex

        for _, index, tail, head in sorted(reserves, key=lambda item: -item[0]):
            a, b = component(tail), component(head)
            if a == b:
                continue
            if size[a] < size[b]:
                a, b = b, a
            representative[b] = a
            size[a] += size[b]
            adjacency[tail].append((head, index, -1))
            adjacency[head].append((tail, index, 1))
        self._set_routes(adjacency, len(edges))
