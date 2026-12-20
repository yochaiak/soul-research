"""Frozen evaluation; write evidence once after receiving an independent seed."""
import hashlib
import itertools
import json
import random
import sys
from pathlib import Path

from law import column_path, pass_path, row_path, table, undo_path
from oracle import combine, conventional_all, decode, encode, product


def worlds(seed):
    rng = random.Random(seed)
    # Exhaustive independent raw histories with fixed initial material.
    for values in itertools.product(range(6), repeat=4):
        yield dict(cohort="main", w=2, h=2, histories=[list(values[:2]), list(values[2:])],
                   initial=[1, 3, 4, 5], shifts=[(rng.randrange(2), rng.randrange(6))],
                   probe=rng.randrange(2), permutation=[[1, 0], [1, 0]])
    for w, h in ((7, 5), (5, 7)):
        for _ in range(128):
            perm = []
            for _ in range(w):
                indices = list(range(h))
                rng.shuffle(indices)
                perm.append(indices)
            yield dict(cohort=f"fresh_{w}x{h}", w=w, h=h,
                       histories=[[rng.randrange(6) for _ in range(w)] for _ in range(h)],
                       initial=[rng.randrange(6) for _ in range(w*h)],
                       shifts=[(rng.randrange(h), rng.randrange(6)) for _ in range(3)],
                       probe=rng.randrange(w), permutation=perm)


def run_trial(world, nonabelian):
    w, h = world["w"], world["h"]
    initial = world["initial"]
    histories = [v[:] for v in world["histories"]]
    group = table(nonabelian)
    field = initial[:]
    contacts = 0
    # Follow the supplied boundary observations, with no target output access.
    for y, history in enumerate(histories):
        path = row_path(w, y)
        for t, incoming in enumerate(history):
            before = field[:]
            outlet = pass_path(field, path, incoming, group)
            contacts += w
            assert outlet == combine([before[k] for k in path], nonabelian, incoming)
            replay = field[:]
            assert undo_path(replay, path, outlet, group) == incoming and replay == before
            # Prefix reached its exact history depth after t+1 exposures.
            assert [field[k] for k in path[:t+1]] == encode(history[:t+1], nonabelian)
    warm = field[:]
    rows, predicted, static_ops = conventional_all(histories, nonabelian)
    assert warm == [value for row in rows for value in row]
    for y, path in enumerate(row_path(w, y) for y in range(h)):
        for j in range(1, w+1):
            assert decode([warm[k] for k in path[:j]], nonabelian) == histories[y][-j:]

    sequential = warm[:]
    warm_outputs, cold_outputs, shuffled_outputs = [], [], []
    noncommuting, commuting = 0, 0
    repeat_outlets = []
    # Select disjoint columns on the same actual field, so each is novel.
    for x in range(w):
        path = column_path(w, h, x)
        response = pass_path(sequential, path, 0, group)
        warm_outputs.append(response)
        contacts += h
        assert response == predicted[x]
        cold = initial[:]
        cold_outputs.append(pass_path(cold, path, 0, group))
        shuffled = warm[:]
        values = [warm[k] for k in path]
        for k, prior in zip(path, world["permutation"][x]):
            shuffled[k] = values[prior]
        assert sorted(shuffled[k] for k in path) == sorted(values)
        shuffled_outputs.append(pass_path(shuffled, path, 0, group))
        for i in range(h-1):
            a, b = values[i:i+2]
            if a == b:
                continue
            intervention = warm[:]
            p, q = path[i:i+2]
            intervention[p], intervention[q] = intervention[q], intervention[p]
            changed = pass_path(intervention, path, 0, group) != predicted[x]
            lacks_commutativity = product(a, b, nonabelian) != product(b, a, nonabelian)
            assert changed == lacks_commutativity
            noncommuting += int(changed)
            commuting += int(not changed)

    # Repeated neutral probes are destructive; h passages must erase the
    # selected column and cannot be indefinitely treated as static reads.
    x = world["probe"]
    path = column_path(w, h, x)
    repeat = warm[:]
    for _ in range(h):
        outlet = pass_path(repeat, path, 0, group)
        repeat_outlets.append(outlet)
    assert all(repeat[k] == 0 for k in path)
    assert pass_path(repeat, path, 0, group) == 0
    for outlet in reversed(repeat_outlets):
        assert undo_path(repeat, path, outlet, group) == 0
    assert repeat == warm

    # Change raw observations, replaying the exact same local law without
    # any objective; earlier complete target values may cease to be valid.
    changed = warm[:]
    for y, incoming in world["shifts"]:
        pass_path(changed, row_path(w, y), incoming, group)
        histories[y] = histories[y][1:] + [incoming]
    new_rows, new_expected, _ = conventional_all(histories, nonabelian)
    assert changed == [value for row in new_rows for value in row]
    new_actual = [pass_path(changed, column_path(w, h, x), 0, group) for x in range(w)]
    assert new_actual == new_expected

    return dict(warm=warm, expected=predicted, warm_outputs=warm_outputs,
                cold_outputs=cold_outputs, shuffled_outputs=shuffled_outputs,
                noncommuting=noncommuting, commuting=commuting,
                repeated=repeat_outlets, new_outputs=new_actual,
                model_primary_contacts=contacts, direct_primary_multiplies=static_ops)


def summarize(archive):
    result = {}
    for record in archive:
        world = record["world"]
        for name, trial in record["trials"].items():
            key = world["cohort"] + "/" + name
            s = result.setdefault(key, dict(worlds=0, probes=0, warm_correct=0, cold_correct=0,
                shuffled_correct=0, worlds_shuffled_lost=0, noncommuting_swaps=0,
                commuting_swaps=0, second_probe_changed=0, changed_history_answers=0,
                contact_count=0, direct_multiplications=0, input_tokens=0))
            p = trial["expected"]
            shuffled_correct = sum(a == b for a, b in zip(p, trial["shuffled_outputs"]))
            s["worlds"] += 1
            s["probes"] += world["w"]
            s["warm_correct"] += sum(a == b for a, b in zip(p, trial["warm_outputs"]))
            s["cold_correct"] += sum(a == b for a, b in zip(p, trial["cold_outputs"]))
            s["shuffled_correct"] += shuffled_correct
            s["worlds_shuffled_lost"] += int(shuffled_correct < len(p))
            s["noncommuting_swaps"] += trial["noncommuting"]
            s["commuting_swaps"] += trial["commuting"]
            s["second_probe_changed"] += int(trial["repeated"][0] != trial["repeated"][1])
            s["changed_history_answers"] += sum(a != b for a, b in zip(p, trial["new_outputs"]))
            s["contact_count"] += trial["model_primary_contacts"]
            s["direct_multiplications"] += trial["direct_primary_multiplies"]
            s["input_tokens"] += world["w"] * world["h"]
    return result


def main():
    seed_string = sys.argv[1]
    seed = int(seed_string, 16)
    archive_path = Path("results.jsonl")
    assert not archive_path.exists(), "Preserve existing evidence"
    freeze = json.loads(Path("freeze.json").read_text())
    for name, digest in freeze.items():
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == digest
    archive = []
    for world in worlds(seed):
        archive.append(dict(world=world, trials={label: run_trial(world, nonabelian)
                      for label, nonabelian in (("S3", True), ("C6", False))}))
    with archive_path.open("x") as file:
        for record in archive:
            file.write(json.dumps(record, separators=(",", ":")) + "\n")
    Path("seed.json").write_text(json.dumps(dict(seed=seed_string), indent=2) + "\n")
    Path("summary.json").write_text(json.dumps(summarize(archive), indent=2) + "\n")


if __name__ == "__main__":
    main()
