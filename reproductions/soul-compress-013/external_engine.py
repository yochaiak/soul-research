"""COMPRESS-013 released-Engine intervention and same-information comparator."""

from collections import Counter
from fractions import Fraction
from functools import reduce
import hashlib
from itertools import islice
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
from time import perf_counter_ns
from typing import NamedTuple

ENGINE_REVISION = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
ENGINE_BINARY = Path(__file__).resolve().parent / "external-engine/target/release/compress013-engine"
MAX_PREFIX_ROWS = 512
MAX_DEPTH = 2
WINDOW_COUNT = 4
LEAVES = tuple(range(4))
TARGETS = (4, 5)
I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
LAW_WIRE = struct.Struct("<4q")


class Program(NamedTuple):
    leaf: int
    laws: tuple[tuple[int, int, int, int], ...]


class Selection(NamedTuple):
    model: tuple[Program, Program]
    descriptors: bytes
    trace: dict


ZERO = Program(0, ())
ZERO_MODEL = (ZERO, ZERO)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _validate_law(law):
    require(len(law) == 4 and all(type(value) is int and I64_MIN <= value <= I64_MAX for value in law),
            "law coefficients exceed signed 64-bit wire")
    require(law[3] > 0 and reduce(math.gcd, law) == 1, "noncanonical law coefficients")


def _program_bytes(program):
    require(program.leaf in LEAVES and 0 <= len(program.laws) <= MAX_DEPTH, "invalid scalar program")
    require(program.laws or program.leaf == 0, "noncanonical fixed-zero program")
    for law in program.laws:
        _validate_law(law)
    return bytes((program.leaf, len(program.laws))) + b"".join(LAW_WIRE.pack(*law) for law in program.laws)


def model_bytes(model):
    require(len(model) == 2, "exactly two scalar programs required")
    if model == ZERO_MODEL:
        return b""
    return b"".join(_program_bytes(program) for program in model)


def read_model(data):
    if data == b"":
        return ZERO_MODEL
    require(isinstance(data, bytes) and 4 <= len(data) <= 4 + 4 * LAW_WIRE.size,
            "invalid scalar model extent")
    pos = 0
    programs = []
    for _ in TARGETS:
        require(pos + 2 <= len(data), "truncated scalar program header")
        leaf, count = data[pos:pos + 2]
        pos += 2
        final = pos + count * LAW_WIRE.size
        require(count <= MAX_DEPTH and final <= len(data), "scalar coefficient or depth extent differs")
        laws = tuple(LAW_WIRE.iter_unpack(data[pos:final]))
        programs.append(Program(leaf, laws))
        pos = final
    model = tuple(programs)
    require(pos == len(data) and model_bytes(model) == data, "trailing or noncanonical scalar description")
    return model


def _forecast(program, leaves):
    if not program.laws:
        return 0
    numerator, denominator = leaves[program.leaf], 1
    for a, b, c, d in program.laws:
        nn, nd, dd = numerator * numerator, numerator * denominator, denominator * denominator
        numerator, denominator = a * nn + b * nd + c * dd, d * dd
    return min(I32_MAX, max(I32_MIN, numerator // denominator))


def predict(model, a, b, lag_a, lag_b):
    leaves = (a, b, lag_a, lag_b)
    return _forecast(model[0], leaves), _forecast(model[1], leaves)


def _observe(rows, source, destination):
    seen = {}
    for index, row in enumerate(rows, 1):
        x, y = row[source], row[destination]
        if x in seen and seen[x] != y:
            return None, "conflicting-repeat", index
        seen[x] = y
        if len(seen) == 4:
            return tuple(seen.items()), None, index
    return None, "insufficient-distinct", len(rows)


def _newton(observations):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = observations
    first = Fraction(y1 - y0, x1 - x0)
    second = Fraction(y2 - y1, x2 - x1)
    a = (second - first) / (x2 - x0)
    b = first - a * (x0 + x1)
    c = y0 - first * x0 + a * x0 * x1
    if a * x3 * x3 + b * x3 + c != y3:
        return None, "inconsistent"
    common = math.lcm(a.denominator, b.denominator, c.denominator)
    return (int(a * common), int(b * common), int(c * common), common), None


def _parse_law(tokens):
    require(len(tokens) == 4, "invalid released Engine law response")
    return tuple(int(value) for value in tokens)


def _acquire_engine(binary, trials, paths):
    request = [f"F {' '.join(str(value) for pair in pairs for value in pair)}" for pairs in trials]
    request.extend(f"S {inner} {outer}" for inner, outer in paths)
    # Stream reads are bounded by the fixed request count. The local pinned
    # binary sees no suffix, path, corpus metadata or file content beyond pairs.
    if sys.platform == "darwin":
        measure = ["/usr/bin/time", "-l"]
        rss_pattern, rss_scale = r"^\s*(\d+)\s+maximum resident set size$", 1
    elif sys.platform == "linux":
        measure = ["/usr/bin/time", "-v"]
        rss_pattern, rss_scale = r"^\s*Maximum resident set size \(kbytes\):\s*(\d+)$", 1024
    else:
        raise ValueError("the released Engine child RSS receiver requires macOS or Linux")
    started = perf_counter_ns()
    process = subprocess.run(
        [*measure, binary], input="\n".join(request) + ("\n" if request else ""),
        text=True, encoding="ascii", capture_output=True, check=True, timeout=10,
        env={"LC_ALL": "C"},
    )
    wall_ns = perf_counter_ns() - started
    match = re.search(rss_pattern, process.stderr, re.MULTILINE)
    require(match is not None and int(match.group(1)) > 0, "released Engine child RSS missing")
    peak_rss_bytes = int(match.group(1)) * rss_scale
    response = process.stdout.splitlines()
    require(len(response) == len(request), "released Engine batch witness count differs")
    fits = []
    for line in response[:len(trials)]:
        marker, *tokens = line.split()
        if marker == "refused":
            require(len(tokens) == 1 and tokens[0] in ("insufficient", "underdetermined", "inconsistent", "overflow"),
                    "unexpected released Engine acquisition refusal")
            fits.append((None, tokens[0]))
        else:
            require(marker == "law", "unexpected released Engine acquisition output")
            fits.append((_parse_law(tokens), None))
    compositions = []
    for line, (inner, outer) in zip(response[len(trials):], paths, strict=True):
        marker, *tokens = line.split()
        expected = (fits[inner][0], fits[outer][0])
        if marker == "unavailable":
            require(not tokens and None in expected, "released Engine omitted available composition")
            compositions.append(None)
        else:
            require(marker == "program" and len(tokens) == 8 and None not in expected,
                    "unexpected released Engine composition response")
            actual = _parse_law(tokens[:4]), _parse_law(tokens[4:])
            require(actual == expected, "released Engine composition changed acquired instructions")
            compositions.append(actual)
    return fits, compositions, wall_ns, peak_rss_bytes


def _uleb_difference(difference):
    value = (difference << 1) if difference >= 0 else ((-difference << 1) - 1)
    result = bytearray()
    while value >= 128:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return result


def _choose(programs, rows, target, compress_frame):
    best = None
    witnesses = []
    zero_frame_bytes = None
    for program in sorted(programs, key=_program_bytes):
        payload = _program_bytes(program)
        residual = bytearray()
        for row in rows:
            residual.extend(_uleb_difference(row[target] - _forecast(program, row)))
        frame_bytes = len(compress_frame(bytes(residual)))
        if program == ZERO:
            zero_frame_bytes = frame_bytes
        rank = (len(payload) + frame_bytes, len(program.laws), payload)
        witnesses.append([payload.hex(), frame_bytes, len(residual)])
        if best is None or rank < best[0]:
            best = rank, program
    return best[1], {
        "tried": witnesses,
        "frame_encodes": len(witnesses),
        "cost_bytes": best[0][0],
        "zero_frame_bytes": zero_frame_bytes,
    }


def _fitting_geometry(rows):
    parsed = tuple(tuple(islice(row, 5)) for row in islice(rows, MAX_PREFIX_ROWS + 1))
    require(1 <= len(parsed) <= MAX_PREFIX_ROWS, "scalar prefix count exceeds bound")
    require(all(len(row) == 4 and all(type(x) is int and I32_MIN <= x <= I32_MAX for x in row) for row in parsed),
            "scalar prefix requires four exact signed i32 values per row")
    enriched = []
    lag_a = lag_b = 0
    for a, b, c, d in parsed:
        enriched.append((a, b, lag_a, lag_b, c, d))
        lag_a, lag_b = a, b
    return enriched


def prepare(rows, backend, *, compress_frame, engine_bin=None, max_depth=2):
    """Evaluate the paid prefix and return decoder-only descriptions and fit receipts."""
    require(backend in ("off", "engine", "conventional"), "unknown scalar acquisition backend")
    require(type(max_depth) is int and max_depth in (1, 2), "unsupported scalar composition depth")
    rows = _fitting_geometry(rows)
    candidates = {target: {ZERO} for target in TARGETS}
    requests, observed_edges, edges, paths, raw_paths = [], [], {}, [], []
    for window in range(WINDOW_COUNT if backend != "off" else 0):
        source_rows = rows[window * len(rows) // WINDOW_COUNT : (window + 1) * len(rows) // WINDOW_COUNT]
        for source in LEAVES:
            destinations = (*LEAVES, *TARGETS) if max_depth == 2 else TARGETS
            for target in destinations:
                if source == target:
                    continue
                pairs, reason, consumed = _observe(source_rows, source, target)
                observed_edges.append({"window": window, "source": source, "target": target,
                                       "observed_rows": consumed, "failure": reason,
                                       "eligible_request": len(requests) if pairs is not None else None})
                if pairs is not None:
                    edges[(window, source, target)] = len(requests)
                    requests.append(pairs)
    if max_depth == 2:
        for window in range(WINDOW_COUNT if backend != "off" else 0):
            for source in LEAVES:
                for mediator in LEAVES:
                    if source == mediator:
                        continue
                    for target in TARGETS:
                        inner = edges.get((window, source, mediator))
                        outer = edges.get((window, mediator, target))
                        if inner is not None and outer is not None:
                            paths.append((inner, outer))
                            raw_paths.append((window, source, mediator, target))
    if backend == "engine":
        binary = Path(engine_bin or ENGINE_BINARY).resolve(strict=True)
        fits, composed, engine_ns, engine_rss = _acquire_engine(binary, requests, paths)
        engine_sha = hashlib.sha256(binary.read_bytes()).hexdigest()
    else:
        fits = [_newton(pairs) for pairs in requests]
        composed = [None if fits[i][0] is None or fits[j][0] is None else (fits[i][0], fits[j][0]) for i, j in paths]
        engine_sha = None
        engine_ns = engine_rss = None
    for edge in observed_edges:
        request_id = edge["eligible_request"]
        if request_id is None:
            continue
        law, failure = fits[request_id]
        if law is not None and not all(I64_MIN <= value <= I64_MAX for value in law):
            failure = "coefficient-overflow"
            law = None
        edge["failure"], edge["law"] = failure, law
        if law is not None and edge["target"] in TARGETS:
            candidates[edge["target"]].add(Program(edge["source"], (law,)))
    compositions = []
    for path, laws in zip(raw_paths, composed, strict=True):
        _, source, _, target = path
        failure = None
        if laws is None:
            failure = "unavailable-edge"
        elif not all(I64_MIN <= value <= I64_MAX for law in laws for value in law):
            failure = "coefficient-overflow"
        else:
            candidates[target].add(Program(source, laws))
        compositions.append({"path": path, "failure": failure})
    selected = tuple(_choose(candidates[target], rows, target, compress_frame) for target in TARGETS)
    model = tuple(result[0] for result in selected)
    ordinary = sum(result[1]["zero_frame_bytes"] for result in selected)
    trained = sum(result[1]["cost_bytes"] for result in selected)
    if ordinary <= trained:
        model = ZERO_MODEL
        trained = ordinary
    trace = {
        "backend": backend,
        "max_depth": max_depth,
        "engine_revision": ENGINE_REVISION if backend == "engine" else None,
        "engine_binary_sha256": engine_sha,
        "engine_batch_invoked": backend == "engine",
        "engine_batch_ns": engine_ns,
        "engine_child_peak_rss_bytes": engine_rss,
        "prefix_count": len(rows),
        "pilot_edges": observed_edges,
        "candidate_compositions": compositions,
        "edge_outcomes": dict(Counter(edge["failure"] or "accepted" for edge in observed_edges)),
        "composition_outcomes": dict(Counter(c["failure"] or "accepted" for c in compositions)),
        "target_scores": [result[1] for result in selected],
        "selected_training_bytes": trained,
        "off_training_bytes": ordinary,
    }
    return Selection(model, model_bytes(model), trace)
