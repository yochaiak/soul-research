"""Regrade a partial-evidence receipt using only Python 3.10+ and the recorded tables.

Usage: python3 -B independent.py trials.jsonl [--expected 256]
Checks internal consistency, not generation provenance or the authenticity of a receipt.
"""
import argparse
from functools import cache
from itertools import permutations
import json
from pathlib import Path

ROWS = range(128)


def require(ok, what):
    if not ok:
        raise ValueError(what)


# Truth-table rows are bits of full-length integers, indexed by switch setting.
SUB = [sum(1 << x for x in ROWS if x & t == x) for t in ROWS]
COLUMNS = [sum(1 << x for x in ROWS if x & t == t) for t in ROWS]


def orders(table):
    require(isinstance(table, str) and len(table) == 128 and set(table) <= set("01"), "bad table")
    values = int(table[::-1], 2)
    mask = 0
    for t in range(1, 128):
        if (SUB[t] & values).bit_count() % 2:
            mask |= 1 << t.bit_count()
    return mask


def relabeled_copy(source, target):
    # Weight histograms are invariant under switch permutations. In the rare
    # event of a collision, check the truth tables under every relabeling.
    def histogram(table):
        bins = [0] * 8
        for x, light in enumerate(table):
            bins[x.bit_count()] += light == "1"
        return bins
    if histogram(source) != histogram(target):
        return False
    for switches in permutations([1 << i for i in range(7)]):
        if all(source[x] == target[sum(bit for i, bit in enumerate(switches) if x >> i & 1)]
               for x in ROWS):
            return True
    return False


def predictions(obs, donor, own, other, oracle):
    measured = sum(1 << x for x, _ in obs)
    lights = sum(y << x for x, y in obs)

    @cache
    def solutions(mask):
        # Lift a basis of the projected columns to entire truth tables. A
        # dependent column leaves one kernel vector, spanning possible changes.
        basis = {}
        changes = dim = 0
        for t, column in enumerate(COLUMNS):
            if t and not (mask >> t.bit_count()) & 1:
                continue
            while pivot := (column & measured).bit_length():
                if pivot not in basis:
                    basis[pivot] = column
                    break
                column ^= basis[pivot]
            else:
                changes |= column
                dim += 1
        answer = 0
        while pivot := ((answer & measured) ^ lights).bit_length():
            if pivot not in basis:
                return 0, (0,) * 128
            answer ^= basis[pivot]
        # With variation at a setting, exactly half of this affine space lights it.
        size = 1 << dim
        return size, tuple(size // 2 if changes >> x & 1 else size * (answer >> x & 1) for x in ROWS)

    def unanimous(*spaces):
        total = sum(count for count, _ in spaces)
        if not total:
            return "?" * 128
        return "".join("0" if n == 0 else "1" if n == total else "?"
                       for n in map(sum, zip(*(ones for _, ones in spaces))))

    @cache
    def fit(*masks):
        return unanimous(*(solutions(m) for m in masks))

    def admissible(mask):
        # Count with both a nonempty singleton block and a nonempty interaction
        # block. Constant freedom is included in all four terms.
        groups = [solutions(m) for m in (mask, mask ^ 2, 2, 0)]
        def count(a, b, c, d):
            return a - b - c + d
        n = count(*(size for size, _ in groups))
        ones = tuple(map(count, *(ones for _, ones in groups)))
        require(n >= 0 and all(0 <= v <= n for v in ones), "invalid support")
        return n, ones

    pair, triple = admissible(6), admissible(10)
    require(pair[0] + triple[0] > 0, "no permissible target model")
    # Compare posterior weights for equally likely families. The intercept and
    # singleton factors cancel. The prior ignores duplicate rejection.
    diff = pair[0] * ((1 << 35) - 1) - triple[0] * ((1 << 21) - 1)
    support = unanimous(pair, triple)
    selected = unanimous(pair if diff > 0 else triple) if diff else support
    imported, public = fit(donor[-1]), fit(6, 10)
    return dict(imported=imported, donor=imported, learned=imported, cold=fit(254),
                first=fit(donor[0]), third=fit(donor[2]), own=fit(own), distractor=fit(other),
                public=public, oracle=fit(oracle), pair_first=fit(6) if solutions(6)[0] else fit(10),
                fallback=public if donor[-1] == 2 else imported,
                invert=public if own == 2 else fit(own ^ 12),
                support=support, map_family=selected)


def regrade(case):
    degrees = case["degrees"]
    sources = case["sources"]
    require(len(degrees) == len(sources) == 3 and set(degrees) <= {2, 3}, "contexts")
    masks = [2 | (1 << d) for d in degrees]
    prefix, relevant = [], {6: [], 10: []}
    for history, allowed in zip(sources, masks):
        require(len(history) == 9, "history length")
        sequence, mask = [], 0
        for table in history:
            learned = orders(table)
            require(learned in (2, allowed), "source family")
            if learned != 2:
                relevant[learned].append(table)
            mask |= learned
            sequence.append(mask)
        prefix.append(sequence)
    require(prefix == case["prefix"], "learned orders")
    require(case["packets"] == [bytes([1, 7, 9, seq[-1]]).hex() for seq in prefix], "packet")
    require(set(case["tests"]) == {"matched", "shift"}, "target conditions")
    for kind, test in case["tests"].items():
        truth, obs = test["truth"], test["obs"]
        oracle = masks[0] if kind == "matched" else masks[0] ^ 12
        require(orders(truth) == oracle, kind + " target family")
        require(not any(relabeled_copy(table, truth) for table in relevant[oracle]),
                kind + " target duplicates a source up to relabeling")
        require(len(obs) == len({x for x, _ in obs}) == 32 and
                all(type(x) is int and x in ROWS and y == int(truth[x]) for x, y in obs),
                kind + " observations")
        expected = predictions(obs, prefix[0], prefix[1][-1], prefix[2][-1], oracle)
        recorded = test["status"]
        for name, prediction in expected.items():
            require(recorded.get(name) == prediction, kind + " prediction " + name)
        hidden = set(ROWS) - {x for x, _ in obs}
        scores = {}
        for name, status in recorded.items():
            require(len(status) == 128 and set(status) <= set("01?"), kind + " status " + name)
            right = sum(status[i] == truth[i] for i in hidden)
            withheld = sum(status[i] == "?" for i in hidden)
            scores[name] = [int(right == 96), right, 96 - right - withheld, withheld]
        require(test["scores"] == scores, kind + " grades")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--expected", type=int, default=256)
    args = parser.parse_args()
    seen = set()
    with args.file.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            try:
                case = json.loads(line)
                key = (tuple(table for group in case["sources"] for table in group),
                       tuple(case["tests"][k]["truth"] for k in ("matched", "shift")))
                require(key not in seen, "duplicate trial")
                seen.add(key)
                regrade(case)
            except (ValueError, KeyError, TypeError, IndexError) as err:
                raise SystemExit(f"Line {number} rejected ({err})") from err
    require(len(seen) == args.expected > 0, f"expected {args.expected} cases, found {len(seen)}")
    print(f"Verified {len(seen)} cases, {3*len(seen)} source profiles, "
          f"{2*len(seen)} targets, 15 full status vectors per target and all grades.")


if __name__ == "__main__":
    main()
