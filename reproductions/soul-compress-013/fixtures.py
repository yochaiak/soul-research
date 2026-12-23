"""Registered synthetic interaction and composition controls."""

import struct

ROWS = 2048
PREFIX = 512
SEEDS = tuple(range(13001, 13005))
MASK64 = (1 << 64) - 1
NULL_XOR = 0xD1B54A32D192ED03
PRODUCT = (2, 0, 1)
PLANTED = {
    "flat": (PRODUCT, (0, 1, 2)),
    "recursive": (PRODUCT, (2, 2, PRODUCT)),
}


def splitmix64(seed):
    state = seed & MASK64
    while True:
        state = (state + 0x9E3779B97F4A7C15) & MASK64
        mixed = ((state ^ (state >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        mixed = ((mixed ^ (mixed >> 27)) * 0x94D049BB133111EB) & MASK64
        yield mixed ^ (mixed >> 31)


def structured(seed):
    stream = splitmix64(seed)
    flat = []
    recursive = []
    previous_a = 0
    for _ in range(ROWS):
        a, b = (next(stream) % 256 - 128 for _ in range(2))
        noise_c, noise_d = (next(stream) % 7 - 3 for _ in range(2))
        product = (a * b) // 64
        c = product + noise_c
        flat_d = previous_a + b + noise_d
        recursive_d = (product * previous_a) // 64 + noise_d
        flat.append((a, b, c, flat_d))
        recursive.append((a, b, c, recursive_d))
        previous_a = a
    return tuple(flat), tuple(recursive)


def null_pair(recursive, seed):
    stream = splitmix64(seed ^ NULL_XOR)
    targets = [(c, d) for _, _, c, d in recursive]
    for start, stop in ((0, PREFIX), (PREFIX, ROWS)):
        for position in range(stop - 1, start, -1):
            other = start + next(stream) % (position - start + 1)
            targets[position], targets[other] = targets[other], targets[position]
    return tuple((a, b, c, d) for (a, b, _, _), (c, d) in zip(recursive, targets, strict=True))


def members():
    for seed in SEEDS:
        flat, recursive = structured(seed)
        yield f"{seed}-flat", flat
        yield f"{seed}-recursive", recursive
        yield f"{seed}-null", null_pair(recursive, seed)


def typed(rows):
    return b"".join(struct.pack("<4i", *row) for row in rows)
