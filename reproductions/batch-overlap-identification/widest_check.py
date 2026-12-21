"""Grade every pair's symmetric tree reserve against an independent max-min closure."""

from forest_check import held_revision_families
from weighted_forest import ReserveWeightedForest


def reference(vertex_count, edges, bounds, anchor):
    widest = [[-1] * vertex_count for _ in range(vertex_count)]
    for (tail, head), (lo, hi), value in zip(edges, bounds, anchor):
        reserve = min(value - lo - 1, hi - value - 1)
        widest[tail][head] = widest[head][tail] = max(widest[tail][head], reserve)
    for through in range(vertex_count):
        for source in range(vertex_count):
            for target in range(vertex_count):
                widest[source][target] = max(widest[source][target],
                    min(widest[source][through], widest[through][target]))
    return widest


def tree_reserve(tree, bounds, anchor, source, target):
    if tree.root[source] != tree.root[target]:
        return -1
    slacks = []
    while source != target:
        if tree.depth[source] < tree.depth[target]:
            source, target = target, source
        edge, _ = tree.parent_edge[source]
        lo, hi = bounds[edge]
        value = anchor[edge]
        slacks.append(min(value - lo - 1, hi - value - 1))
        source = tree.parent[source]
    return min(slacks)


if __name__ == "__main__":
    pairs = connected = 0
    for edges, bounds, anchor, _ in held_revision_families():
        tree = ReserveWeightedForest(8, edges, bounds, anchor)
        expected = reference(8, edges, bounds, anchor)
        for source in range(8):
            for target in range(source):
                observed = tree_reserve(tree, bounds, anchor, source, target)
                if observed != expected[source][target]:
                    raise AssertionError((edges, bounds, anchor, source, target, observed))
                pairs += 1
                connected += observed >= 0
    print(f"maximum symmetric reserve agrees on {pairs} pairs, {connected} connected")
