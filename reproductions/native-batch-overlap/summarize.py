"""Show per-receipt medians from the native raw pairs."""
import csv
import statistics
import sys


def main(path):
    receipts = {}
    with open(path, newline="") as data:
        for row in csv.DictReader(data):
            name = row["receipt"]
            if name not in receipts:
                receipts[name] = {"cells": int(row["cells"]), "times": {}}
            receipts[name]["times"].setdefault(row["phase"], []).append(int(row["ns"]))
    print("receipt cells batch_ms directed_ms class_gain full_batch_ms full_directed_ms full_gain")
    for name, group in receipts.items():
        times = {phase: statistics.median(values) for phase, values in group["times"].items()}
        batch = times["classifier_Batch"]
        directed = times["classifier_Directed"]
        full_batch = times["full_Batch"]
        full_directed = times["full_Directed"]
        print(
            f"{name} {group['cells']} {batch / 1e6:.3f} {directed / 1e6:.3f}"
            f" {(1 - batch / directed) * 100:.1f}% {full_batch / 1e6:.3f} {full_directed / 1e6:.3f}"
            f" {(1 - full_batch / full_directed) * 100:.1f}%"
        )


if __name__ == "__main__":
    main(sys.argv[1])
