"""Bounded discrete predictive-state proposals and deterministic prefix rankings."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cache

from wire import encode_integer


I32_MIN = -(1 << 31)
I32_MAX = (1 << 31) - 1
MAX_SAMPLES = 4_096
MIN_SUPPORT = 8
MAX_STATES = 6
HISTORY_COUNT = 9
ZERO_HISTORY = 4
ENTROPY_SCALE = 256
BOS = 256
SINGLE = (0,) * HISTORY_COUNT
LAST_SIGN = (0, 1, 2) * 3
FULL_HISTORY = tuple(range(HISTORY_COUNT))


@dataclass(frozen=True)
class Model:
    partition: tuple[int, ...]
    transitions: tuple[int, ...]
    increments: tuple[int, ...]
    support: tuple[int, ...]
    initial_state: int


@dataclass(frozen=True)
class FitRefusal:
    partition: tuple[int, ...]
    support: tuple[int, ...]


@dataclass(frozen=True)
class FitBatch:
    models: tuple[Model, ...]
    refusals: tuple[FitRefusal, ...]
    prefix_samples: int
    candidate_count: int
    pooled_observations: int


@dataclass(frozen=True)
class RankEntry:
    model: Model
    score_units: int
    residual_units: int
    metadata_bytes: int
    residual_byte_count: int


@dataclass(frozen=True)
class RankWork:
    candidate_count: int
    residual_samples: int
    residual_bytes: int
    context_count: int
    occupied_bins: int
    log_terms: int


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _i32(value):
    return type(value) is int and I32_MIN <= value <= I32_MAX


def _samples(samples):
    _require(isinstance(samples, (tuple, list)) and len(samples) <= MAX_SAMPLES,
             "expected a bounded list or tuple of i32 samples")
    _require(all(map(_i32, samples)), "sample outside signed i32 range")
    return samples


def _sign_index(difference):
    return 1 + int(difference > 0) - int(difference < 0)


def _transition_table(partition):
    rows = [None] * (max(partition) + 1)
    for history, state in enumerate(partition):
        start = 3 * (history % 3)
        row = partition[start:start + 3]
        if rows[state] is not None and rows[state] != row:
            return None
        rows[state] = row
    return tuple(target for row in rows for target in row)


def _partitions(prefix, classes):
    if len(prefix) == HISTORY_COUNT:
        yield prefix
        return
    for label in range(min(classes + 1, MAX_STATES)):
        yield from _partitions((*prefix, label), max(classes, label + 1))


@cache
def partitions():
    """Canonical lexicographic right congruences with at most six classes."""
    return tuple(q for q in _partitions((0,), 1) if _transition_table(q) is not None)


def _validated_partition(partition):
    _require(isinstance(partition, (tuple, list)) and len(partition) == HISTORY_COUNT,
             "expected nine history labels")
    partition = tuple(partition)
    classes = 0
    for label in partition:
        _require(type(label) is int and 0 <= label <= classes, "noncanonical partition labels")
        classes = max(classes, label + 1)
    transitions = _transition_table(partition)
    _require(transitions is not None, "partition has inconsistent causal transitions")
    return partition, transitions


def _observe(prefix):
    history = ZERO_HISTORY
    previous = 0
    observations = []
    for sample in _samples(prefix):
        difference = sample - previous
        observations.append((history, difference))
        history = 3 * (history % 3) + _sign_index(difference)
        previous = sample
    return observations, history


def _fit(observations, terminal, partition, transitions, min_support):
    pools = [[] for _ in range(len(transitions) // 3)]
    for history, increment in observations:
        pools[partition[history]].append(increment)
    support = tuple(map(len, pools))
    if min(support) < min_support:
        return FitRefusal(partition, support)
    for pool in pools:
        pool.sort()
    increments = tuple(pool[(len(pool) - 1) // 2] for pool in pools)
    return Model(partition, transitions, increments, support, partition[terminal])


def fit_candidate(prefix, partition, *, min_support=MIN_SUPPORT):
    """Fit a fixed partition, retaining the reason for a support refusal."""
    _require(type(min_support) is int and 0 < min_support <= MAX_SAMPLES, "invalid minimum support")
    partition, transitions = _validated_partition(partition)
    observations, terminal = _observe(prefix)
    return _fit(observations, terminal, partition, transitions, min_support)


def fit(prefix, partition, *, min_support=MIN_SUPPORT):
    result = fit_candidate(prefix, partition, min_support=min_support)
    return result if isinstance(result, Model) else None


def fit_candidates(prefix):
    """Fit the identical full cheap candidate set for both rankings."""
    observations, terminal = _observe(prefix)
    models, refusals = [], []
    grammar = partitions()
    for partition in grammar:
        result = _fit(observations, terminal, partition, _transition_table(partition), MIN_SUPPORT)
        (models if isinstance(result, Model) else refusals).append(result)
    return FitBatch(tuple(models), tuple(refusals), len(observations), len(grammar),
                    len(observations) * len(grammar))


def residual_bytes(samples, model, *, previous=0, state=None):
    """Encode exact residuals from only the previous sample and causal state."""
    _require(_i32(previous), "previous sample outside signed i32 range")
    state = model.partition[ZERO_HISTORY] if state is None else state
    _require(type(state) is int and 0 <= state < len(model.increments), "invalid initial state")
    wire = bytearray()
    for sample in _samples(samples):
        estimate = max(I32_MIN, min(I32_MAX, previous + model.increments[state]))
        wire.extend(encode_integer(sample - estimate))
        state = model.transitions[3 * state + _sign_index(sample - previous)]
        previous = sample
    return bytes(wire)


def _log_units(n):
    return (n ** ENTROPY_SCALE).bit_length() - 1


def _entropy_units(wire, method, log):
    if method == "order0":
        contexts = (Counter(wire),) if wire else ()
    else:
        conditional = defaultdict(Counter)
        previous = BOS
        for byte in wire:
            conditional[previous][byte] += 1
            previous = byte
        contexts = tuple(conditional.values())
    units = bins = 0
    for counts in contexts:
        total = sum(counts.values())
        units += total * log(total) - sum(count * log(count) for count in counts.values())
        bins += len(counts)
    return units, len(contexts), bins


def rank(prefix, models, *, method, model_cost):
    """Rank all eligible fits without calling the actual residual compressor."""
    _require(method in ("order0", "conditional"), "unknown proposal ranking")
    prefix = _samples(prefix)
    log = cache(_log_units)
    ranked = []
    residual_total = context_total = bin_total = 0
    for model in models:
        residual = residual_bytes(prefix, model)
        metadata = model_cost(model)
        _require(type(metadata) is int and metadata >= 0, "invalid model byte cost")
        units, contexts, bins = _entropy_units(residual, method, log)
        ranked.append(RankEntry(model, units + 8 * ENTROPY_SCALE * metadata, units, metadata, len(residual)))
        residual_total += len(residual)
        context_total += contexts
        bin_total += bins
    ranked.sort(key=lambda entry: (entry.score_units, len(entry.model.increments), entry.model.partition))
    work = RankWork(len(ranked), len(prefix) * len(ranked), residual_total,
                    context_total, bin_total, context_total + bin_total)
    return tuple(ranked), work
