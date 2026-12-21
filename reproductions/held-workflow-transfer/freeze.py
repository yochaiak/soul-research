#!/usr/bin/env python3
"""Emit the fixed paired-workflow panel from independent random streams."""

import json
import random

DESIGN_SEED = 551810
RECODING_SEED = 574229
DEPTHS = (4, 5, 6, 7)
REPEATS = 3


def main():
    design = random.Random(DESIGN_SEED)
    recoding = random.Random(RECODING_SEED)
    lanes = []
    for horizon in DEPTHS:
        for repeat in range(REPEATS):
            leaves = 2**horizon
            donor = design.randrange(leaves // 2, leaves)
            interior = design.choice([n for n in range(1, leaves - 1) if n != donor])
            ref_bits = "".join(str(design.randrange(2)) for _ in range(2 * leaves - 2))
            cases = [
                ("renamed-equivalent", None),
                ("aligned-edit", donor),
                ("misleading-donor", 0),
                ("different-edit", interior),
            ]
            design.shuffle(cases)
            lanes.append({
                "id": f"H{horizon}-{repeat + 1}",
                "horizon": horizon,
                "reference_bits": ref_bits,
                "reference_recoding": recoding.randrange(2**32),
                "donor": {"edit": format(donor, f"0{horizon}b"),
                          "recoding": recoding.randrange(2**32)},
                "held": [
                    {"scenario": name,
                     "edit": None if edit is None else format(edit, f"0{horizon}b"),
                     "recoding": recoding.randrange(2**32)}
                    for name, edit in cases
                ],
            })
    print(json.dumps({"design_seed": DESIGN_SEED, "recoding_seed": RECODING_SEED,
                      "lanes": lanes}, indent=2))


if __name__ == "__main__":
    main()
