"""Independent finite proof checks for observation and rejection boundaries."""

from fractions import Fraction as F
from functools import lru_cache
from itertools import product


SINGLE_FAILURE = ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))


def cost_vectors(rejected, saved):
    """Enumerate realized vectors by information partitions, not budget recursion."""

    @lru_cache(maxsize=None)
    def partition(step, indices):
        if step == len(rejected):
            return {tuple(0 for _ in indices)}

        # Cold supplies no observed class, so the information set stays as it is.
        vectors = set(partition(step + 1, indices))
        compatible = tuple(i for i in indices if not SINGLE_FAILURE[i][step])
        rejected_here = tuple(i for i in indices if SINGLE_FAILURE[i][step])

        for left, right in product(
            partition(step + 1, compatible), partition(step + 1, rejected_here)
        ):
            outcomes = dict(zip(compatible, (v - saved[step] for v in left)))
            outcomes.update(zip(rejected_here, (v + rejected[step] for v in right)))
            vectors.add(tuple(outcomes[i] for i in indices))
        return vectors

    return partition(0, tuple(range(len(SINGLE_FAILURE))))


def oblivious_control():
    vectors = cost_vectors((1, 1, 1), (1, 2, 1))
    assert min(map(max, vectors)) == -1

    skip_middle = (-2, -2, -2, 0)
    conditional_middle = (-3, -2, -1, -3)
    assert skip_middle in vectors and conditional_middle in vectors
    mixture = tuple(F(a + b, 2) for a, b in zip(skip_middle, conditional_middle))
    assert mixture == (F(-5, 2), F(-2), F(-3, 2), F(-3, 2))

    # A fixed prior over two oblivious failure paths gives a lower bound
    # for every deterministic policy and hence for every randomized mixture.
    lower = min(F(3, 4) * v[2] + F(1, 4) * v[3] for v in vectors)
    assert max(mixture) == lower == F(-3, 2)
    print('Oblivious mixture gives exact -3/2 instead of deterministic -1.')


def rejected_work_control():
    saved = (2, 2, 4)
    surcharges = [F(amount, 4) for amount in range(25)] + [F(4, 3)]
    for delay in surcharges:
        rejected = (2 + delay,) * 3
        best = min(map(max, cost_vectors(rejected, saved)))
        assert best == min(0, -4 + delay)

        # Compare with the original unconditional three-probe baseline.
        always = [sum(rejected[i] if bad else -saved[i] for i, bad in enumerate(path))
                  for path in SINGLE_FAILURE]
        assert max(always) == -2 + delay
        shared_saved = tuple(gain - delay for gain in saved)
        assert min(map(max, cost_vectors(rejected, shared_saved))) == min(0, -4 + 3 * delay)
    print('26 price panels: break-even surcharge is 4 on rejection only, 4/3 on every try.')


def gated_rule(path, delay=0):
    """Original conditional policy with mandatory cold fallback on breach."""
    failures = 0
    total = 60
    for step, bad in enumerate(path):
        if failures > 1 or (step == 2 and failures == 0):
            continue
        if bad:
            total += 2 + delay
            failures += 1
        else:
            total -= (2, 2, 4)[step]
    return total


def breach_control():
    outside = [path for path in product((0, 1), repeat=3) if sum(path) > 1]
    for delay in map(F, (0, F(1, 2), 1, F(3, 2))):
        covered = max(gated_rule(path, delay) for path in SINGLE_FAILURE)
        breached = max(gated_rule(path, delay) for path in outside)
        assert (covered, breached) == (56 + delay, 64 + 2 * delay)
        threshold = (4 - delay) / (8 + delay)
        assert (1 - threshold) * covered + threshold * breached == 60
    print('With no late cost, the original policy breaks even at breach probability 1/2.')


if __name__ == '__main__':
    oblivious_control()
    rejected_work_control()
    breach_control()
