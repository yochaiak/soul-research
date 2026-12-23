"""Registered synthetic state controls for COMPRESS-012."""

from itertools import accumulate
import struct

MASK = (1 << 64) - 1
SEEDS = tuple(range(12001, 12009))
COUNT = 4096
PREFIX = 1024
PLANTED_PARTITION = (0, 0, 1, 0, 0, 1, 0, 0, 2)
CENTERS = (1200, 2400, -1800)


def splitmix64(seed):
    state = seed & MASK
    while True:
        state = (state + 0x9E3779B97F4A7C15) & MASK
        mixed = ((state ^ (state >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        mixed = ((mixed ^ (mixed >> 27)) * 0x94D049BB133111EB) & MASK
        yield mixed ^ (mixed >> 31)


def make_increments(seed):
    random = splitmix64(seed)
    older = recent = 0
    increments = []
    for _ in range(COUNT):
        state = PLANTED_PARTITION[3 * (older + 1) + recent + 1]
        event = next(random) % 32
        jitter = next(random) % 11 - 5
        if event == 0:
            increment = 0
        elif event == 1:
            increment = 600
        elif event == 2:
            increment = -600
        else:
            increment = CENTERS[state] + jitter
        increments.append(increment)
        older, recent = recent, (increment > 0) - (increment < 0)
    return increments


def permuted(increments, seed):
    random = splitmix64(seed ^ 0xD1B54A32D192ED03)
    values = list(increments)
    for start, stop in ((0, PREFIX), (PREFIX, COUNT)):
        for index in range(stop - 1, start, -1):
            other = start + next(random) % (index - start + 1)
            values[index], values[other] = values[other], values[index]
    return values


def members():
    for seed in SEEDS:
        original = make_increments(seed)
        yield f"{seed}-structured", tuple(accumulate(original))
        yield f"{seed}-null", tuple(accumulate(permuted(original, seed)))


def typed(samples):
    return struct.pack(f"<{len(samples)}i", *samples)
