"""Run with python3 -B check_comparators.py. Exhaustive three-switch oracle."""
from itertools import product
from random import Random

from comparators import _counts, _decide, scan, strong


def all_worlds(d):
    terms = ((3, 5, 6) if d == 2 else (7,))
    worlds = []
    for intercept, singles, subset in product(range(2), range(1, 8), range(1, 1 << len(terms))):
        active = [t for j, t in enumerate(terms) if subset >> j & 1]
        worlds.append(tuple((intercept + (singles & x).bit_count()
                             + sum(x & t == t for t in active)) % 2 for x in range(8)))
    return worlds


def oracle():
    worlds = [all_worlds(2), all_worlds(3)]

    def status(tables):
        return ''.join(str(tables[0][x]) if tables and len({t[x] for t in tables}) == 1
                       else '?' for x in range(8))

    # All possible partial observations, including contradictory model evidence.
    checked = 0
    for bits in product((None, 0, 1), repeat=8):
        obs = [(x, y) for x, y in enumerate(bits) if y is not None]
        fits = [[t for t in group if all(t[x] == y for x, y in obs)] for group in worlds]
        counts = _counts(3, obs)
        for i, (population, size, ones) in enumerate(counts):
            assert population == len(worlds[i]) and size == len(fits[i])
            assert ones == [sum(t[x] for t in fits[i]) for x in range(8)]
        m = max(len(f) / len(g) for f, g in zip(fits, worlds))
        best = [t for f, g in zip(fits, worlds) if len(f) / len(g) == m for t in f]
        assert _decide(counts) == {'support': status(fits[0] + fits[1]),
                                    'map_family': status(best)}
        checked += 1
    return checked


class Probes:
    def __init__(self, labels):
        self.labels = labels
        self.read = set()

    def __getitem__(self, x):
        assert x.bit_count() <= 3 and x not in self.read
        self.read.add(x)
        return self.labels[x]


def smoke():
    rng = Random(384)
    for d in (2, 3):
        for t in range(1, 128):
            if t.bit_count() != d:
                continue
            linear = ''.join(str((x & 19).bit_count() % 2) for x in range(128))
            table = ''.join(str(int(linear[x]) ^ int(x & t == t) ^ 1) for x in range(128))
            history = [Probes(linear), Probes(table), Probes(linear)]
            mask = (1 << d) | 2
            assert scan(history) == [2, mask, mask]
            assert all(len(h.read) == 64 for h in history)
            obs = [(x, int(table[x])) for x in rng.sample(range(128), 32)]
            pred = strong(obs)
            assert pred == strong(reversed(obs))
            assert all(v == '?' or v == table[x] for x, v in enumerate(pred['support']))
            assert all(s[x] == str(y) for s in pred.values() for x, y in obs)
            assert all(s == table for s in strong([(x, int(y)) for x, y in enumerate(table)]).values())


if __name__ == '__main__':
    smoke()
    print('All 56 interaction probes and', oracle(), 'partial three-switch transcripts passed.')
