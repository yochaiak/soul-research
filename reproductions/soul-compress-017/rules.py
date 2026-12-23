"""Portable causal byte rules and the frozen fixed-grid comparison."""

from dataclasses import dataclass
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import NamedTuple


GRID_PATH = Path(__file__).resolve().parent.parent / "soul-compress-016" / "axes.py"
grid_spec = spec_from_file_location("compress017_prior_grid", GRID_PATH)
grid = module_from_spec(grid_spec)
grid_spec.loader.exec_module(grid)

PREFIX = grid.PREFIX_BYTES
THRESHOLDS = (8, 32, 64)
KEEP, HORIZONTAL, VERTICAL, BOTH, SHORT, GATED = range(6)
CIRCULAR_DISTANCE = tuple(min(value, 256 - value) for value in range(256))


class Rule(NamedTuple):
    op: int
    p: int
    q: int
    r: int


@dataclass(frozen=True)
class PortableProbe:
    layouts: tuple[Rule, ...]
    bands: tuple
    compared_lags: int
    pair_count: int


IDENTITY = Rule(KEEP, 0, 0, 0)


def validate(rule):
    """Check a wire descriptor and return its canonical named fields."""
    if not isinstance(rule, tuple) or len(rule) != 4 or any(type(value) is not int for value in rule):
        raise ValueError("invalid portable rule descriptor")
    op, p, q, r = rule
    if op in (KEEP, HORIZONTAL, VERTICAL, BOTH):
        grid.validate(rule)
        return Rule(*rule)
    if op == SHORT and 1 <= p <= grid.STEP_CAP and q == r == 0:
        return Rule(*rule)
    if op == GATED and 1 <= p <= grid.STEP_CAP and q in THRESHOLDS and r == 0:
        return Rule(*rule)
    raise ValueError("unsupported portable rule descriptor")


def _predict(data, index, step, threshold):
    previous_error = (data[index - 1] - data[index - 1 - step]) & 255
    if CIRCULAR_DISTANCE[previous_error] <= threshold:
        return data[index - step]
    return 0


def forward(data, rule):
    """Apply one length-preserving rule to the original bytes."""
    if not isinstance(data, bytes):
        raise ValueError("expected whole data as bytes")
    layout = validate(rule)
    if layout.op <= BOTH:
        return grid.forward(data, layout)
    step = layout.p
    if layout.op == SHORT:
        return data[:step] + bytes((current - prior) & 255
                                   for prior, current in zip(data, memoryview(data)[step:]))
    return data[:step + 1] + bytes((data[index] - _predict(data, index, step, layout.q)) & 255
                                  for index in range(step + 1, len(data)))


def inverse(data, rule):
    """Restore bytes using only the descriptor and reconstructed history."""
    if not isinstance(data, bytes):
        raise ValueError("expected encoded data as bytes")
    layout = validate(rule)
    if layout.op <= BOTH:
        return grid.inverse(data, layout)
    restored = bytearray(data)
    step = layout.p
    if layout.op == SHORT:
        for index in range(step, len(restored)):
            restored[index] = (restored[index] + restored[index - step]) & 255
    else:
        for index in range(step + 1, len(restored)):
            prediction = _predict(restored, index, step, layout.q)
            restored[index] = (restored[index] + prediction) & 255
    return bytes(restored)


def portable_probe(prefix):
    """Generate portable candidates from four short lags in an opaque donor prefix."""
    if not isinstance(prefix, bytes) or len(prefix) != PREFIX:
        raise ValueError("expected one anonymous 16 KiB prefix")
    lags = grid.prior_geometry.probe(prefix)
    layouts = [IDENTITY]
    for near in lags.bands[0]:
        layouts.append(Rule(SHORT, near.lag, 0, 0))
        layouts.extend(Rule(GATED, near.lag, threshold, 0) for threshold in THRESHOLDS)
    return PortableProbe(tuple(sorted(layouts)), lags.bands, lags.compared_lags, lags.pair_count)


def grid_probe(prefix):
    """Run the unchanged COMPRESS-016 fixed-grid probe on a donor prefix."""
    return grid.probe(prefix)
