#!/usr/bin/env python3
"""Replay the published Cycle 57 transition tables without the website runtime."""

import json
import sys
from collections import deque
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_table(model, commands):
    reset = model["reset"]
    table = model["transitions"]
    require(reset in table, "missing reset row")
    for state, row in table.items():
        require(set(row) == set(commands),
                f"{state} must define exactly the commands {', '.join(commands)}")
        for command, (target, output) in row.items():
            require(target in table and target != reset,
                    f"{state}/{command} has an invalid target")
            require(type(output) is int and output in (0, 1),
                    f"{state}/{command} has a non-binary output")

    reachable = {reset}
    pending = [reset]
    while pending:
        for target, _ in table[pending.pop()].values():
            if target not in reachable:
                reachable.add(target)
                pending.append(target)

    require(reachable == set(table), "table has an unreachable state")
    require(len(reachable) - 1 == model["state_bound"],
            "reachable post-command state count differs from the declared bound")


def replay(table, state, word):
    outputs = []
    for command in word:
        state, output = table[state][command]
        outputs.append(output)
    return state, outputs


def distinguishing_suffix(table, commands, left, right):
    """Return a shortest suffix that produces different response sequences."""
    pending = deque([(left, right, "")])
    visited = {(left, right)}
    while pending:
        left, right, prefix = pending.popleft()
        for command in commands:
            left_next, left_output = table[left][command]
            right_next, right_output = table[right][command]
            suffix = prefix + command
            if left_output != right_output:
                return suffix
            pair = (left_next, right_next)
            if pair not in visited:
                visited.add(pair)
                pending.append((left_next, right_next, suffix))
    return None


def verify(fixture):
    commands = fixture["commands"]
    words = fixture["reset_words"]
    cached_prefix = fixture["cached_prefix"]
    extension = fixture["extension"]
    require(words[0].startswith(cached_prefix), "cached prefix was not observed")
    results = []
    for name, model in fixture["models"].items():
        validate_table(model, commands)
        reset, table = model["reset"], model["transitions"]
        traces = [replay(table, reset, word) for word in words]
        prefix_outputs = ["".join(map(str, outputs)) for _, outputs in traces]
        require(prefix_outputs == fixture["expected_prefix_outputs"],
                f"{name} has unexpected prefix responses: {prefix_outputs}")
        cached = traces[0][1][len(cached_prefix) - 1]
        _, continued = replay(table, traces[-1][0], extension)
        require(continued == [model["expected_seventh"]],
                f"{name} has an unexpected seventh response: {continued}")
        suffix = distinguishing_suffix(table, commands,
                                       table[reset]["a"][0], table[reset]["b"][0])
        require(suffix == model["expected_distinguishing_suffix"],
                f"{name} has an unexpected distinguishing suffix: {suffix!r}")
        future = "equivalent futures" if suffix is None else f"distinguished by {suffix}"
        results.append(
            f"{name}: {words[0]} -> {prefix_outputs[0]}, {words[-1]} -> "
            f"{prefix_outputs[-1]}, {words[-1]}{extension} -> {continued[0]} "
            f"(seventh), cached {cached_prefix} -> {cached}, a/b {future}"
        )

    try:
        validate_table(fixture["malformed_control"], commands)
    except ValueError as error:
        require(str(error) == "steady must define exactly the commands a, b",
                f"control was refused for a different reason: {error}")
        results.append(f"malformed control refused: {error}")
    else:
        raise ValueError("malformed control was accepted")
    return results


def main():
    try:
        fixture = json.loads(Path(__file__).with_name("fixture.json").read_text(
            encoding="utf-8"
        ))
        for result in verify(fixture):
            print(result)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Cycle 57 verification failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
