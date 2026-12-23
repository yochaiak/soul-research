"""Bounded, format-blind lag discovery and reversible whole-byte layouts."""

from dataclasses import dataclass
from functools import cache
from typing import NamedTuple


PREFIX_CAP = 16 * 1024
LAG_CAP = 4096
PAIR_CAP = 512
BAND_CEILINGS = (32, 512, LAG_CAP)
RETAIN_PER_BAND = 4
COMPOSE_PER_BAND = 2

KEEP, STRIDE_DELTA, LANES, LANES_DELTA, COMPOSE_DELTA = range(5)


class Layout(NamedTuple):
    operation: int
    first: int
    second: int


class Lag(NamedTuple):
    lag: int
    entropy_q8: int
    circular_l1: int


@dataclass(frozen=True)
class Probe:
    layouts: tuple[Layout, ...]
    bands: tuple[tuple[Lag, ...], ...]
    compared_lags: int
    pair_count: int


IDENTITY = Layout(KEEP, 0, 0)
_CIRCULAR_DISTANCE = tuple(min(value, 256 - value) for value in range(256))


@cache
def _log_q8(count):
    return (count ** 256).bit_length() - 1


def _band_scores(prefix, compared_lags, pair_count):
    span = len(prefix) - compared_lags
    endpoints = tuple(compared_lags + index * span // pair_count for index in range(pair_count))
    current = tuple(prefix[position] for position in endpoints)
    total = pair_count * _log_q8(pair_count)
    bands = []
    lower = 1
    for ceiling in BAND_CEILINGS:
        trials = []
        for lag in range(lower, min(ceiling, compared_lags) + 1):
            histogram = [0] * 256
            for value, position in zip(current, endpoints, strict=True):
                residual = (value - prefix[position - lag]) & 255
                histogram[residual] += 1
            nonzero = [(value, count) for value, count in enumerate(histogram) if count]
            entropy = total - sum(count * _log_q8(count) for _, count in nonzero)
            circular = sum(_CIRCULAR_DISTANCE[value] * count for value, count in nonzero)
            trials.append(Lag(lag, entropy, circular))
        trials.sort(key=lambda trial: (trial.entropy_q8, trial.circular_l1, trial.lag))
        bands.append(tuple(trials[:RETAIN_PER_BAND]))
        lower = ceiling + 1
    return tuple(bands)


def probe(prefix):
    """Find useful lag candidates without file names, dimensions, or format syntax."""
    if not isinstance(prefix, bytes) or len(prefix) > PREFIX_CAP:
        raise ValueError("expected a byte prefix of at most 16 KiB")
    compared_lags = min(LAG_CAP, len(prefix) // 4)
    if not compared_lags:
        return Probe((IDENTITY,), ((), (), ()), 0, 0)
    pair_count = min(PAIR_CAP, len(prefix) - compared_lags)
    bands = _band_scores(prefix, compared_lags, pair_count)
    layouts = {IDENTITY}
    for band in bands:
        for trial in band:
            layouts.add(Layout(STRIDE_DELTA, trial.lag, 0))
            if trial.lag >= 2:
                layouts.add(Layout(LANES, trial.lag, 0))
                layouts.add(Layout(LANES_DELTA, trial.lag, 0))
    for near in bands[0][:COMPOSE_PER_BAND]:
        for band in bands[1:]:
            for far in band[:COMPOSE_PER_BAND]:
                layouts.add(Layout(COMPOSE_DELTA, near.lag, far.lag))
    return Probe(tuple(sorted(layouts)), bands, compared_lags, pair_count)


def validate(layout):
    """Check the exact encodable descriptor and return its named fields."""
    if not isinstance(layout, tuple) or len(layout) != 3 or any(type(part) is not int for part in layout):
        raise ValueError("invalid reversible-layout descriptor")
    operation, first, second = layout
    if operation == KEEP and first == second == 0:
        return IDENTITY
    if operation == STRIDE_DELTA and 1 <= first <= LAG_CAP and second == 0:
        return Layout(*layout)
    if operation in (LANES, LANES_DELTA) and 2 <= first <= LAG_CAP and second == 0:
        return Layout(*layout)
    if operation == COMPOSE_DELTA and 1 <= first <= BAND_CEILINGS[0] < second <= LAG_CAP:
        return Layout(*layout)
    raise ValueError("unsupported reversible-layout descriptor")


def _stride_delta(data, stride):
    return data[:stride] + bytes((current - prior) & 255
                                 for prior, current in zip(data, memoryview(data)[stride:]))


def _stride_restore(data, stride):
    restored = bytearray(data)
    for index in range(stride, len(data)):
        restored[index] = (restored[index] + restored[index - stride]) & 255
    return bytes(restored)


def _lane_gather(data, width):
    return b"".join(data[lane::width] for lane in range(width))


def _lane_restore(data, width):
    restored = bytearray(len(data))
    width_quotient, width_remainder = divmod(len(data), width)
    offset = 0
    for lane in range(width):
        end = offset + width_quotient + (lane < width_remainder)
        restored[lane::width] = data[offset:end]
        offset = end
    return bytes(restored)


def forward(data, layout):
    """Materialize the registered whole-file layout without changing its length."""
    if not isinstance(data, bytes):
        raise ValueError("expected whole input as bytes")
    operation, first, second = validate(layout)
    if operation == STRIDE_DELTA:
        return _stride_delta(data, first)
    if operation == LANES:
        return _lane_gather(data, first)
    if operation == LANES_DELTA:
        return _stride_delta(_lane_gather(data, first), 1)
    if operation == COMPOSE_DELTA:
        return _stride_delta(_stride_delta(data, first), second)
    return data


def inverse(data, layout):
    """Restore original byte order from the descriptor and the laid-out bytes."""
    if not isinstance(data, bytes):
        raise ValueError("expected whole layout as bytes")
    operation, first, second = validate(layout)
    if operation == STRIDE_DELTA:
        return _stride_restore(data, first)
    if operation == LANES:
        return _lane_restore(data, first)
    if operation == LANES_DELTA:
        return _lane_restore(_stride_restore(data, 1), first)
    if operation == COMPOSE_DELTA:
        return _stride_restore(_stride_restore(data, second), first)
    return data
