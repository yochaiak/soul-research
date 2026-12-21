#!/usr/bin/env python3
"""Grade each frozen specimen by literally enumerating every bounded word."""

import json
from itertools import product
from pathlib import Path


def transcript(bit_row, word, edit):
    # Compact fixture stores incoming edge bits in breadth-first order.
    # This evaluator addresses them directly, without a state table or probe.
    out = []
    node = 1
    prefix = ""
    for symbol in word:
        prefix += symbol
        node = 2 * node + int(symbol)
        bit = int(bit_row[node - 2])
        if prefix == edit:
            bit ^= 1
        out.append(bit)
    return out


def main():
    path = Path(__file__).with_name("held.json")
    panel = json.loads(path.read_text(encoding="utf-8"))
    grades = {}
    for lane in panel["lanes"]:
        lane_grades = []
        for case in lane["held"]:
            first = None
            different = 0
            for length in range(1, lane["horizon"] + 1):
                for letters in product("01", repeat=length):
                    word = "".join(letters)
                    reference = transcript(lane["reference_bits"], word, None)
                    observation = transcript(lane["reference_bits"], word, case["edit"])
                    if observation != reference:
                        if first is None:
                            first = {"word": word, "reference": reference, "held": observation}
                        different += 1
            lane_grades.append({"shortest": first, "different_words": different})
        grades[lane["id"]] = lane_grades
    print(json.dumps(grades, indent=2))


if __name__ == "__main__":
    main()
