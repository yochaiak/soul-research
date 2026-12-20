"""Post-freeze archive audit with independent scalar path simulation.

This file deliberately does not import the medium, oracle, or study.
"""
import json
from itertools import permutations
from pathlib import Path

PERM = list(permutations([0, 1, 2]))


def multiply(a, b, group):
    if group == "C6":
        return (a + b) % 6
    return PERM.index(tuple(PERM[a][i] for i in PERM[b]))


def contact_path(cargo, values, group):
    """Return the new chain of residents and the emitted carrier."""
    replaced = []
    for value in values:
        replaced.append(cargo)
        cargo = multiply(cargo, value, group)
    return replaced, cargo


def audit_record(world, trial, group):
    w, h = world["w"], world["h"]
    contacts = 0
    inverse_checks = 0
    rows = [world["initial"][i*w:(i+1)*w] for i in range(h)]
    for row, inputs in zip(rows, world["histories"]):
        for input_token in inputs:
            new, outlet = contact_path(input_token, row, group)
            contacts += w
            prior = []
            outputs = new[1:] + [outlet]
            for old_cargo, new_cargo in zip(new, outputs):
                previous = next(a for a in range(6) if multiply(old_cargo, a, group) == new_cargo)
                prior.append(previous)
                inverse_checks += 1
            assert prior == row and new[0] == input_token
            row[:] = new
    assert [k for row in rows for k in row] == trial["warm"]
    assert trial["model_primary_contacts"] == w*w*h + w*h
    assert trial["direct_primary_multiplies"] == h*w*(w-1)//2 + w*h
    columns = [list(values) for values in zip(*rows)]
    original = [[world["initial"][y*w+x] for y in range(h)] for x in range(w)]
    swaps = dict(noncommuting=0, commuting=0)
    for x, column in enumerate(columns):
        _, expected = contact_path(0, column, group)
        assert expected == trial["expected"][x] == trial["warm_outputs"][x]
        assert contact_path(0, original[x], group)[1] == trial["cold_outputs"][x]
        shuffled = [column[k] for k in world["permutation"][x]]
        assert contact_path(0, shuffled, group)[1] == trial["shuffled_outputs"][x]
        contacts += 3*h
        for p in range(h-1):
            q = p+1
            if column[p] == column[q]:
                continue
            intervention = column[:]
            intervention[p], intervention[q] = intervention[q], intervention[p]
            changed = contact_path(0, intervention, group)[1] != expected
            contacts += h
            swaps["noncommuting" if changed else "commuting"] += 1
    assert all(trial[key] == value for key, value in swaps.items())
    column = columns[world["probe"]][:]
    outlets = []
    for _ in range(h):
        column, outlet = contact_path(0, column, group)
        contacts += h
        outlets.append(outlet)
    assert outlets == trial["repeated"] and column == [0]*h
    for y, incoming in world["shifts"]:
        rows[y], _ = contact_path(incoming, rows[y], group)
        contacts += w
    for x, col in enumerate(zip(*rows)):
        assert contact_path(0, col, group)[1] == trial["new_outputs"][x]
        contacts += h
    return contacts, inverse_checks


def main():
    counters = dict(law_worlds=0, independent_contacts=0, inverse_checked_acquisition_contacts=0,
                    archived_probe_outputs=0, repeat_probe_outputs=0)
    for line in Path("results.jsonl").read_text().splitlines():
        rec = json.loads(line)
        world = rec["world"]
        for group, trial in rec["trials"].items():
            c, i = audit_record(world, trial, group)
            counters["law_worlds"] += 1
            counters["independent_contacts"] += c
            counters["inverse_checked_acquisition_contacts"] += i
            counters["archived_probe_outputs"] += 4*world["w"]
            counters["repeat_probe_outputs"] += world["h"]
    with Path("audit.json").open("x") as f:
        json.dump(counters, f, indent=2)
        f.write("\n")
    print(json.dumps(counters))


if __name__ == "__main__":
    main()
