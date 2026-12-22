"""Compare exact finite observation policies with literal partition refinement."""
from functools import cache
from itertools import combinations, product
from math import inf


def adaptive_cost(universe, target, reads):
    @cache
    def solve(states):
        if not states & target or not states & ~target:
            return 0
        costs = []
        for read in reads:
            yes = states & read
            no = states & ~read
            if yes and no:
                costs.append(1 + max(solve(yes), solve(no)))
        return min(costs, default=inf)

    return solve(universe)


def predicts_target(states, target):
    if not states or (states & target and states & ~target):
        return None
    return int(bool(states & target))


def predict(universe, target, reads, transcript):
    states = universe
    for read_index, value in transcript:
        if not 0 <= read_index < len(reads) or value not in (0, 1):
            return None
        read = reads[read_index]
        states &= read if value else ~read
    return predicts_target(states, target)


def fixed_cost(rows, labels):
    width = len(rows[0])
    for size in range(width + 1):
        for columns in combinations(range(width), size):
            signatures = {}
            for row, label in zip(rows, labels):
                signature = tuple(row[column] for column in columns)
                if signatures.setdefault(signature, label) != label:
                    break
            else:
                return size
    return inf


def literal_depth(rows, labels):
    """Grow every attainable partition of the unresolved transcript blocks."""
    def mixed(block):
        return len({labels[state] for state in block}) > 1

    initial = tuple(range(len(rows)))
    if not mixed(initial):
        return 0
    partitions = {frozenset((initial,))}
    for depth in range(1, len(rows)):
        next_partitions = set()
        for blocks in partitions:
            choices = []
            for block in blocks:
                splits = set()
                for column in range(len(rows[0])):
                    zero = tuple(state for state in block if rows[state][column] == 0)
                    one = tuple(state for state in block if rows[state][column] == 1)
                    if zero and one:
                        splits.add(tuple(part for part in (zero, one) if mixed(part)))
                choices.append(splits)
            for refinements in product(*choices):
                unresolved = frozenset(part for split in refinements for part in split)
                if not unresolved:
                    return depth
                next_partitions.add(unresolved)
        partitions = next_partitions
    return inf


def bits(mask, width):
    return tuple((mask >> position) & 1 for position in range(width))


def masks(rows, labels):
    universe = (1 << len(rows)) - 1
    target = sum(label << index for index, label in enumerate(labels))
    reads = tuple(sum(bit << index for index, bit in enumerate(column))
                  for column in zip(*rows))
    return universe, target, reads


def verify_census():
    counts = dict(ambiguous=0, tied=0, adaptive_win=0)
    partitions = tuple(range(1, 8))  # Exclude complements by holding state 3 at zero.
    for size in range(len(partitions) + 1):
        for reads in combinations(partitions, size):
            rows = tuple(tuple((read >> state) & 1 for read in reads) for state in range(4))
            for target in range(16):
                labels = bits(target, 4)
                adaptive = adaptive_cost(15, target, reads)
                literal = literal_depth(rows, labels)
                fixed = fixed_cost(rows, labels)
                assert adaptive == literal
                assert adaptive <= fixed
                assert (adaptive == inf) == (fixed == inf)
                signatures = set(rows)
                for signature in signatures:
                    matching = {label for row, label in zip(rows, labels) if row == signature}
                    expected = next(iter(matching)) if len(matching) == 1 else None
                    assert predict(15, target, reads, enumerate(signature)) == expected
                if adaptive == inf:
                    counts['ambiguous'] += 1
                elif adaptive == fixed:
                    counts['tied'] += 1
                else:
                    counts['adaptive_win'] += 1
    assert sum(counts.values()) == 2048
    print(f"Census of 2048 cases: {counts}")


def verify_examples():
    for width in (1, 2, 3):
        cells = 1 << width
        rows = tuple(product((0, 1), repeat=width + cells))
        labels = tuple(row[width + sum(bit << index for index, bit in enumerate(row[:width]))]
                       for row in rows)
        universe, target, reads = masks(rows, labels)
        adaptive = adaptive_cost(universe, target, reads)
        fixed = fixed_cost(rows, labels)
        assert (adaptive, fixed) == (width + 1, width + cells)
        assert adaptive_cost(universe, target, (0,)) == inf
        assert adaptive_cost(universe, target, reads[:-1]) == inf
        selected_address = tuple((index, 1) for index in range(width))
        assert predict(universe, target, reads[:-1], selected_address) is None
        assert predict(universe, target, reads, selected_address + ((len(reads) - 1, 1),)) == 1
        assert predict(universe, target, reads, ((0, 0), (0, 1))) is None
        assert predict(universe, target, reads, ((len(reads), 0),)) is None
        print(f"Address readouts {width}: adaptive {adaptive}, fixed {fixed}; passive and missing sensor refuse")

    rows = tuple(product((0, 1), repeat=5))
    labels = tuple(sum(row) % 2 for row in rows)
    assert adaptive_cost(*masks(rows, labels)) == fixed_cost(rows, labels) == 5
    print("Parity: adaptive 5, fixed 5; malformed and inconsistent readouts refuse")

    # An adverse scope change supplied during review. The first response came
    # from the old address and the second from the new state.
    old_state, new_state = (0, 1, 0), (1, 0, 1)
    rows = tuple(product((0, 1), repeat=3))
    labels = tuple(row[1 + row[0]] for row in rows)
    universe, target, reads = masks(rows, labels)
    stale_transcript = ((0, old_state[0]), (1, new_state[1]))
    assert predict(universe, target, reads, stale_transcript) == 0
    assert new_state[1 + new_state[0]] == 1
    print("Drift control: coherent stationary transcript predicts 0; actual new target is 1")


if __name__ == '__main__':
    verify_census()
    verify_examples()
