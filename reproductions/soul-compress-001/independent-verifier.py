#!/usr/bin/env python3
"""Independent rational-arithmetic check for the COMPRESS-001 ordered Scope panel."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from struct import Struct
from tempfile import TemporaryDirectory


DEPTH = 16
DRIVE = Fraction(4, 3)
SCALE = 3 * 4**17
COORDINATES = Struct("<qq")
HEADER = Struct("<4sBI")
HISTORY = Struct(">H")
WORD_COUNT = 2**DEPTH
TRAJECTORY_BYTES = DEPTH * COORDINATES.size
MASK = (1 << 64) - 1


def contact(incoming, resident):
    """Apply the published WEAK contact transfer to two rational spins."""
    slip = incoming - resident
    distance = abs(slip)
    if distance <= DRIVE:
        magnitude = 3 * distance / 4
    elif distance <= Fraction(12, 7):
        magnitude = 2 - 3 * distance / 4
    elif distance <= 2:
        magnitude = distance - 1
    else:
        magnitude = Fraction(1)
    transfer = magnitude if slip >= 0 else -magnitude
    return incoming - transfer, resident + transfer


def coordinate_tree():
    """Enumerate ordered histories from rest without the Engine or pilot code."""
    states = [(Fraction(0), Fraction(0))]
    levels = []
    for _ in range(DEPTH):
        next_states = []
        coordinates = []
        for first, second in states:
            for incoming in (-DRIVE, DRIVE):
                carrier, next_first = contact(incoming, first)
                _, next_second = contact(carrier, second)
                next_states.append((next_first, next_second))
                scaled = [x * SCALE for x in (next_first, next_second)]
                if any(x.denominator != 1 for x in scaled):
                    raise ValueError("published coordinate scale cannot represent a spin")
                coordinates.append(COORDINATES.pack(*(int(x) for x in scaled)))
        levels.append(coordinates)
        states = next_states
    return levels


def render(levels, history):
    return b"".join(
        level[history >> (DEPTH - depth)] for depth, level in enumerate(levels, 1)
    )


def decode(levels, archive):
    if len(archive) < HEADER.size:
        raise ValueError("missing command header")
    magic, mode, count = HEADER.unpack_from(archive)
    if magic != b"SCA1":
        raise ValueError("incorrect command format")
    payload = archive[HEADER.size:]
    if mode == 0 and len(payload) == count:
        return payload
    if mode == DEPTH and 0 < count <= (64 << 20) // TRAJECTORY_BYTES:
        if len(payload) == count * HISTORY.size:
            return b"".join(
                render(levels, history) for (history,) in HISTORY.iter_unpack(payload)
            )
    if mode == 255 and count == WORD_COUNT and not payload:
        return b"".join(render(levels, history) for history in range(count))
    raise ValueError("incorrect command mode, count or payload length")


def ordered_panel(levels):
    return b"".join(render(levels, history) for history in range(WORD_COUNT))


def history_archive(histories):
    return HEADER.pack(b"SCA1", DEPTH, len(histories)) + b"".join(
        HISTORY.pack(history) for history in histories
    )


def splitmix(seed, count):
    """Generate the checksum-independent public protocol controls."""
    state = seed
    for _ in range(count):
        state = (state + 0x9E3779B97F4A7C15) & MASK
        shifted = state ^ (state >> 30)
        first = (shifted * 0xBF58476D1CE4E5B9) & MASK
        second = ((first ^ (first >> 27)) * 0x94D049BB133111EB) & MASK
        yield second ^ (second >> 31)


def run(executable, *arguments, input_bytes=None):
    result = subprocess.run(
        [str(executable), *arguments], input=input_bytes, capture_output=True,
        check=True, timeout=90,
    )
    return result.stdout


def cross_check(executable, levels, expanded, ordered, implicit, census):
    if json.loads(run(executable, "census")) != census:
        raise ValueError("Engine census differs from independent enumeration")
    histories = [word & 0xFFFF for word in splitmix(0xA1CE80C611EAD515, 4096)]
    sampled = b"".join(render(levels, history) for history in histories)
    out_of_law = bytes([sampled[0] ^ 1]) + sampled[1:]
    pseudorandom = b"".join(
        value.to_bytes(8, "little") for value in splitmix(0xDD1930D396B4E2A1, 1 << 17)
    )
    repository = Path(__file__).resolve().parents[2]
    public_source = run("git", "-C", str(repository), "show",
                        "53743fb5a7dbac90f4e60d02dffc9252006cdcae:tools/replay_wasm.mjs")
    panels = {
        "ordered": (expanded, ordered),
        "sampled": (sampled, history_archive(histories)),
    }
    for name, source in {
        "out-of-law": out_of_law, "pseudorandom": pseudorandom, "public-source": public_source,
    }.items():
        panels[name] = (source, HEADER.pack(b"SCA1", 0, len(source)) + source)
    scores = {}
    with TemporaryDirectory() as directory:
        run(executable, "fixtures", directory)
        for name, (source, expected_archive) in panels.items():
            if name != "public-source":
                path = Path(directory) / f"{name}.bin"
                if path.read_bytes() != source:
                    raise ValueError(f"Engine-generated {name} differs byte-for-byte")
            written = run(executable, "encode", input_bytes=source)
            if written != expected_archive:
                raise ValueError(f"unexpected archive bytes for {name}")
            if decode(levels, written) != source:
                raise ValueError(f"independent reader mishandled {name}")
            if run(executable, "decode", input_bytes=expected_archive) != source:
                raise ValueError(f"Engine-backed reader mishandled {name}")
            scores[name] = {
                "complete_archive_bytes": len(written),
                "original_bytes": len(source),
                "restored_exactly_by_both_readers": True,
            }
    if run(executable, "decode", input_bytes=implicit) != expanded:
        raise ValueError("Engine-backed reader disagrees with enumeration baseline")
    return scores


def verify(scope_archive, scope_expansion, executable):
    levels = coordinate_tree()
    per_depth = [len(set(level)) for level in levels]
    distinct = len({pair for level in levels for pair in level})
    enumerated = sum(2**depth for depth in range(1, DEPTH + 1))
    if distinct != enumerated:
        raise ValueError(f"{enumerated - distinct} coordinate collisions")

    # Complete the command-list and enumeration baselines independently.
    ordered_archive = history_archive(range(WORD_COUNT))
    implicit = HEADER.pack(b"SCA1", 255, WORD_COUNT)
    expanded = ordered_panel(levels)
    if decode(levels, ordered_archive) != expanded:
        raise ValueError("command list changes reconstructed bytes")
    if decode(levels, implicit) != expanded:
        raise ValueError("implicit enumeration changes reconstructed bytes")
    if scope_archive is not None and scope_archive.read_bytes() != ordered_archive:
        raise ValueError("Engine-backed command archive differs byte-for-byte")
    if scope_expansion is not None and scope_expansion.read_bytes() != expanded:
        raise ValueError("Engine-generated trajectory panel differs byte-for-byte")

    # A fixed-order decoder can recover this panel from a separate mode plus
    # depth and count. That mode cannot encode a panel with a changed order.
    reverse_two = history_archive([1, 0])
    ascending_two = expanded[:2 * TRAJECTORY_BYTES]
    if decode(levels, reverse_two) == ascending_two:
        raise ValueError("changed trajectory order was lost")
    for damaged in (ordered_archive[:-1], ordered_archive + b"\x00"):
        try:
            decode(levels, damaged)
        except ValueError:
            continue
        raise ValueError("accepted an incorrect command payload length")

    result = {
        "all_depth_distinct_coordinates": distinct,
        "command_archive_bytes": len(ordered_archive),
        "command_archive_sha256": sha256(ordered_archive).hexdigest(),
        "command_payload_bytes": WORD_COUNT * HISTORY.size,
        "engine_archive_exact_match": None if scope_archive is None else True,
        "engine_expansion_exact_match": None if scope_expansion is None else True,
        "enumeration_recipe_bytes": len(implicit),
        "expanded_bytes": len(expanded),
        "expanded_sha256": sha256(expanded).hexdigest(),
        "per_depth_distinct_coordinates": per_depth,
    }
    if executable is not None:
        result["engine_cross_check"] = cross_check(
            executable, levels, expanded, ordered_archive, implicit,
            {"across_depths": distinct, "by_depth": per_depth},
        )
        result["engine_archive_exact_match"] = True
        result["engine_expansion_exact_match"] = True
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-archive", type=Path)
    parser.add_argument("--engine-expansion", type=Path)
    parser.add_argument("--engine", type=Path, help="run the full check against a built Rust study")
    args = parser.parse_args()
    executable = args.engine.resolve() if args.engine else None
    print(json.dumps(verify(args.engine_archive, args.engine_expansion, executable), indent=2))


if __name__ == "__main__":
    main()
