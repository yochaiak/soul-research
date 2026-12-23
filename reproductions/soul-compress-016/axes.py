"""Format-blind, bounded byte-grid layout discovery and inversion."""

from collections import Counter
from dataclasses import dataclass
from functools import cache
import importlib.util
from pathlib import Path
from typing import NamedTuple


HERE = Path(__file__).resolve().parent
LAGS_FILE = HERE.parent / "soul-compress-015" / "geometry.py"
lag_spec = importlib.util.spec_from_file_location("compress016_prior_geometry", LAGS_FILE)
prior_geometry = importlib.util.module_from_spec(lag_spec)
lag_spec.loader.exec_module(prior_geometry)

PREFIX_BYTES = 16 * 1024
ORIGIN_CAP = 128
ORIGIN_WIRE_CAP = 4096
STEP_CAP = 32
ROW_CAP = 4096
MAX_LAYOUTS = 61

KEEP, HORIZONTAL, VERTICAL, BOTH = range(4)


class Layout(NamedTuple):
    op: int
    origin: int
    step: int
    row: int


class OriginScore(NamedTuple):
    origin: int
    entropy_q8: int
    circular_l1: int


class Alignment(NamedTuple):
    step: int
    row: int
    origin: int
    trials: tuple[OriginScore, ...]


@dataclass(frozen=True)
class Probe:
    layouts: tuple[Layout, ...]
    bands: tuple
    compared_lags: int
    pair_count: int
    alignments: tuple[Alignment, ...]


IDENTITY = Layout(KEEP, 0, 0, 0)
CIRCLE = tuple(min(value, 256 - value) for value in range(256))


def validate(layout):
    """Return a named, encodable descriptor."""
    if not isinstance(layout, tuple) or len(layout) != 4 or any(type(value) is not int for value in layout):
        raise ValueError("invalid grid descriptor")
    op, origin, step, row = layout
    if op == KEEP and origin == step == row == 0:
        return IDENTITY
    if (op in (HORIZONTAL, VERTICAL, BOTH) and 0 <= origin <= ORIGIN_WIRE_CAP
            and 1 <= step <= STEP_CAP < row <= ROW_CAP):
        return Layout(*layout)
    raise ValueError("unsupported grid descriptor")


def _horizontal(data, origin, step, row):
    output = bytearray(data[:origin])
    source = memoryview(data)
    for start in range(origin, len(data), row):
        end = min(start + row, len(data))
        first = min(start + step, end)
        output.extend(source[start:first])
        previous_end = start + end - first
        output.extend((current - previous) & 255
                      for previous, current in zip(source[start:previous_end], source[first:end], strict=True))
    return bytes(output)


def _horizontal_inverse(data, origin, step, row):
    output = bytearray(data)
    for start in range(origin, len(data), row):
        for index in range(start + step, min(start + row, len(data))):
            output[index] = (output[index] + output[index - step]) & 255
    return bytes(output)


def _vertical(data, origin, row):
    start = origin + row
    source = memoryview(data)
    return data[:start] + bytes((current - previous) & 255
                                for previous, current in zip(source[origin:], source[start:]))


def _vertical_inverse(data, origin, row):
    output = bytearray(data)
    for index in range(origin + row, len(data)):
        output[index] = (output[index] + output[index - row]) & 255
    return bytes(output)


def forward(data, layout):
    """Apply the two optional causal differences modulo 256, without resizing."""
    if not isinstance(data, bytes):
        raise ValueError("expected whole data as bytes")
    op, origin, step, row = validate(layout)
    if op in (HORIZONTAL, BOTH):
        data = _horizontal(data, origin, step, row)
    if op in (VERTICAL, BOTH):
        data = _vertical(data, origin, row)
    return data


def inverse(data, layout):
    """Restore the original grid bytes, including any partial final row."""
    if not isinstance(data, bytes):
        raise ValueError("expected grid data as bytes")
    op, origin, step, row = validate(layout)
    if op in (VERTICAL, BOTH):
        data = _vertical_inverse(data, origin, row)
    if op in (HORIZONTAL, BOTH):
        data = _horizontal_inverse(data, origin, step, row)
    return data


@cache
def _log_q8(count):
    return pow(count, 256).bit_length() - 1


def _measure_origin(prefix, origin, step, row):
    counts = Counter(_vertical(_horizontal(prefix, origin, step, row), origin, row))
    count = len(prefix)
    entropy = count * _log_q8(count) - sum(n * _log_q8(n) for n in counts.values())
    circular = sum(CIRCLE[byte] * n for byte, n in counts.items())
    return OriginScore(origin, entropy, circular)


def probe(prefix):
    """Discover candidate grids and origins from a fixed opaque byte prefix."""
    if not isinstance(prefix, bytes) or len(prefix) != PREFIX_BYTES:
        raise ValueError("expected one anonymous 16 KiB prefix")
    lags = prior_geometry.probe(prefix)
    near, middle, far = lags.bands
    rows = (*middle[:1], *far[:4])
    layouts = {IDENTITY}
    alignments = []
    for step_candidate in near[:2]:
        step = step_candidate.lag
        for row_candidate in rows:
            row = row_candidate.lag
            trials = tuple(_measure_origin(prefix, origin, step, row)
                           for origin in range(ORIGIN_CAP + 1))
            best = min(trials, key=lambda score: (score.entropy_q8, score.circular_l1, score.origin)).origin
            alignments.append(Alignment(step, row, best, trials))
            for offset in (0, best):
                for op in (HORIZONTAL, VERTICAL, BOTH):
                    layouts.add(Layout(op, offset, step, row))
    return Probe(tuple(sorted(layouts)), lags.bands, lags.compared_lags, lags.pair_count, tuple(alignments))
