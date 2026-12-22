"""Frozen independent check for all 1..4 observations and up to 3 binary sensors.

For each state/readout table and each binary target, enumerate literal shallow
trees and fixed sets, compare with minimax recursion, and print exact tallies.
Rows represent possible states. Columns represent exact, stationary sensors.
"""

from collections import Counter
from functools import lru_cache
from itertools import combinations, product


def determine_partition(rows, evaluate):
    return tuple(evaluate(row) for row in rows)


def separates(labels, partition):
    buckets = {}
    for case, label in zip(partition, labels):
        if case in buckets and buckets[case] != label:
            return False
        buckets[case] = label
    return True


def literal_parts(rows, sensor_count):
    options = range(sensor_count)
    sets = {0: {tuple(0 for _ in rows)}}
    for depth in range(1, sensor_count + 1):
        sets[depth] = {
            determine_partition(rows, lambda row: tuple(row[k] for k in subset))
            for subset in combinations(options, depth)
        }
    adaptive = {0: sets[0]}
    if sensor_count >= 1:
        adaptive[1] = sets[1]
    if sensor_count >= 2:
        # Every depth-2 tree embeds in a full template. A branch that stops
        # early can be extended by any query and identical terminal outputs.
        adaptive[2] = {
            determine_partition(
                rows,
                lambda row: (row[root], row[right if row[root] else left]),
            )
            for root, left, right in product(options, repeat=3)
        }
    if sensor_count >= 3:
        # If depth <= 2 failed, all three distinct sensors are enough iff
        # any policy, including one of depth three, is enough.
        adaptive[3] = sets[3]
    return sets, adaptive


def literal_minimum(labels, partitions):
    return next(
        (
            depth
            for depth, group in partitions.items()
            if any(separates(labels, partition) for partition in group)
        ),
        None,
    )


def recurrence(rows, labels):
    @lru_cache(None)
    def best(support):
        if len({labels[i] for i in support}) == 1:
            return 0
        costs = []
        for sensor in range(len(rows[0])):
            low = tuple(i for i in support if rows[i][sensor] == 0)
            high = tuple(i for i in support if rows[i][sensor] == 1)
            if low and high:
                left, right = best(low), best(high)
                if left is not None and right is not None:
                    costs.append(1 + max(left, right))
        return min(costs, default=None)

    return best(tuple(range(len(rows))))


def check_all():
    for states in range(1, 5):
        for sensors in range(4):
            tallies = Counter()
            first_gap = None
            for rows in product(tuple(product((0, 1), repeat=sensors)), repeat=states):
                fixed_parts, tree_parts = literal_parts(rows, sensors)
                for labels in product((0, 1), repeat=states):
                    adaptive = literal_minimum(labels, tree_parts)
                    fixed = literal_minimum(labels, fixed_parts)
                    assert adaptive == recurrence(rows, labels)
                    if fixed is None:
                        assert adaptive is None
                        tallies["refuse"] += 1
                    elif adaptive == fixed:
                        tallies["tie"] += 1
                    else:
                        assert adaptive < fixed
                        tallies["strict"] += 1
                        if first_gap is None:
                            first_gap = (rows, labels, adaptive, fixed)
            assert (first_gap is not None) == (states == 4 and sensors == 3)
            print(states, sensors, sum(tallies.values()), tallies["refuse"], tallies["tie"], tallies["strict"])
            if first_gap:
                print("first_gap", first_gap)


def check_address():
    for bits in (0, 1, 2):
        group = tuple(product((0, 1), repeat=bits + 2**bits))
        labels = tuple(row[sum(v << i for i, v in enumerate(row[:bits])) + bits] for row in group)
        fixed = next(
            d for d in range(len(group[0])+1)
            if any(separates(labels, determine_partition(group, lambda row: tuple(row[j] for j in indexes)))
                   for indexes in combinations(range(len(group[0])), d))
        )
        assert recurrence(group, labels) == bits + 1
        assert fixed == bits + 2**bits
        assert not separates(labels, tuple(0 for _ in group))
        for omit in range(len(group[0])):
            assert not separates(labels, determine_partition(group, lambda row: row[:omit] + row[omit + 1:]))
        print("address", bits, len(group), bits + 1, fixed, "all single-omission controls refused exact coverage")


if __name__ == "__main__":
    check_all()
    check_address()
