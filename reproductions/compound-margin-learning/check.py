"""Exact controls for composing unseen signed changes."""

from basis import EchelonRepairs, NormalizedMemo, PairRouteMemo


def refuse(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError('invalid proposal was accepted')


def main():
    edges = ((0, 2), (1, 3), (0, 3), (1, 2))
    first = {0: 1, 1: 1, 2: -1, 3: -1}
    second = {1: 1, 3: -1}
    unseen = {0: 2, 2: -2, 1: -1, 3: 1}
    bounds = ((0, 7),) * len(edges)
    anchor = (3, 3, 3, 3)
    # The requested change is 2 * first - 3 * second.
    basis = EchelonRepairs(edges)
    whole = NormalizedMemo(edges)
    pairs = PairRouteMemo(edges)
    for strategy in (basis, whole, pairs):
        strategy.observe(first, {0: 1, 1: 1})
        strategy.observe(second, {1: 1})
    expected = {0: (0, 7, 5), 1: (0, 7, 2)}
    for strategy in (basis, pairs):
        received = {edge: (lo, hi, value) for edge, lo, hi, value in strategy.plan(bounds, anchor, unseen)}
        assert received == expected
        refuse(lambda: strategy.plan(bounds, (6, 3, 3, 3), unseen))
    refuse(lambda: whole.plan(bounds, anchor, unseen))
    refuse(lambda: basis.plan(bounds, anchor, {0: 1, 3: -1}))
    print('Composed an unseen signed repair and refused saturation and an unsupported direction.')


if __name__ == '__main__':
    main()
