#!/usr/bin/env python3
"""Independent parser, causal inverse and matched predictive-state experiment audit."""

import argparse
from collections import Counter
import ctypes
from functools import lru_cache
from hashlib import sha256
import importlib.util
import io
from itertools import pairwise
import json
from pathlib import Path
import platform
import re
import resource
import struct
import subprocess
import sys
from time import perf_counter_ns
import zlib


HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "soul-compress-002" / "paid-residual" / "independent.py"
MAX_SAMPLES = 4096
PREFIX = 1024
SEEDS = range(12001, 12009)
I32_MIN = -(2**31)
I32_MAX = 2**31 - 1
DIFFERENCE_MAX = 2**32 - 1
MASK64 = 2**64 - 1
RSS_LIMIT = 64 * 1024**2
WALL_NS = 30 * 10**9
START_HISTORY = 4
HEADER = struct.Struct("<4sIIBIII")
INT = struct.Struct("<i")


def require(statement, message):
    if not statement:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def load_entropy():
    spec = importlib.util.spec_from_file_location("compress012_independent_entropy", REFERENCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ENTROPY = load_entropy()


def sample_bytes(values):
    return b"".join(INT.pack(value) for value in values)


def samples(raw):
    return tuple(value for value, in INT.iter_unpack(raw))


def splitmix64(initial):
    state = initial
    while True:
        state = (state + 0x9E3779B97F4A7C15) & MASK64
        value = ((state ^ (state >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & MASK64
        yield value ^ (value >> 31)


def integrate(increments):
    values = []
    total = 0
    for difference in increments:
        total += difference
        require(I32_MIN <= total <= I32_MAX, "fixture left the signed i32 domain")
        values.append(total)
    return tuple(values)


def fixture(seed):
    draws = splitmix64(seed)
    older = previous = 0
    steps = []
    for _ in range(MAX_SAMPLES):
        center = 1200 if previous <= 0 else (2400 if older <= 0 else -1800)
        selector, jitter = next(draws) % 32, next(draws) % 11 - 5
        change = (0, 600, -600)[selector] if selector < 3 else center + jitter
        steps.append(change)
        older, previous = previous, change
    shuffled = steps.copy()
    permutation = splitmix64(seed ^ 0xD1B54A32D192ED03)
    for low, high in ((0, PREFIX), (PREFIX, len(steps))):
        for i in reversed(range(low + 1, high)):
            j = low + next(permutation) % (i - low + 1)
            shuffled[i], shuffled[j] = shuffled[j], shuffled[i]
        require(Counter(steps[low:high]) == Counter(shuffled[low:high]), "paired null changed a registered segment's multiset")
    planted, null = integrate(steps), integrate(shuffled)
    require(planted[PREFIX - 1] == null[PREFIX - 1] and planted[-1] == null[-1], "paired null changed an integration boundary")
    return {f"{seed}-structured": planted, f"{seed}-null": null}


def sign(value):
    return 2 if value > 0 else (0 if value < 0 else 1)


def clipped(value):
    return max(I32_MIN, min(I32_MAX, value))


def histories(observations):
    previous = 0
    history = START_HISTORY
    for raw in observations:
        step = raw - previous
        yield history, previous, raw, step
        history = 3 * (history % 3) + sign(step)
        previous = raw


def fit_terminals(observations):
    prev = earlier = last = 0
    for value in observations:
        earlier, last = last, value - prev
        prev = value
    return 3 * sign(earlier) + sign(last)


def partition_generator():
    frontier = [(0,)]
    while len(frontier[0]) < 9:
        frontier = [p + (i,) for p in frontier for i in range(max(p) + 2)]
    return frontier


def transitions(partition):
    by_class = {}
    for history, group in enumerate(partition):
        following = tuple(partition[3 * (history % 3) + i] for i in range(3))
        if group in by_class and by_class[group] != following:
            return None
        by_class[group] = following
    return tuple(value for group in range(len(by_class)) for value in by_class[group])


@lru_cache(maxsize=1)
def grammar():
    found = {q: table for q in partition_generator() if max(q) < 6 and (table := transitions(q)) is not None}
    require(Counter(max(q) + 1 for q in found) == {1: 1, 2: 3, 3: 22, 4: 39, 5: 42, 6: 45},
            "independent congruence quotient counts differ")
    return found


def unsigned_uleb(value):
    digits = bytearray()
    while value >= 128:
        value, digit = divmod(value, 128)
        digits.append(digit + 128)
    digits.append(value)
    return bytes(digits)


def difference_wire(value):
    require(-DIFFERENCE_MAX <= value <= DIFFERENCE_MAX, "signed difference is outside maximum i32 separation")
    return unsigned_uleb(2 * value if value >= 0 else -2 * value - 1)


def take_difference(stream):
    number = 0
    original = bytearray()
    for exponent in range(5):
        byte = stream.read(1)
        require(len(byte) == 1, "truncated canonical signed difference")
        original.extend(byte)
        current = byte[0]
        number += (current % 128) * 128**exponent
        if current < 128:
            value = number // 2 if number % 2 == 0 else -(number // 2) - 1
            require(difference_wire(value) == original, "noncanonical signed difference")
            return value
    raise ValueError("signed difference exceeds five bytes")


def paid_table_size(increments):
    count = len(increments)
    width = (count - 1).bit_length()
    return 2 + (3 * count * width + 7) // 8 + sum(len(difference_wire(change)) for change in increments)


@lru_cache(maxsize=None)
def log_units(value):
    require(value > 0, "entropy logarithm of empty bucket")
    return (value**256).bit_length() - 1


def symbol_entropy(bucket):
    mass = sum(bucket.values())
    return mass * log_units(mass) - sum(n * log_units(n) for n in bucket.values()) if mass else 0


def conditional_entropy(wire):
    contexts = {}
    for previous, current in pairwise((256, *wire)):
        if previous not in contexts:
            contexts[previous] = Counter()
        contexts[previous][current] += 1
    return sum(symbol_entropy(group) for group in contexts.values()), len(contexts), sum(map(len, contexts.values()))


def fit_record(q, table, rows, terminal):
    k = max(q) + 1
    cohorts = [sorted(step for history, _, _, step in rows if q[history] == state) for state in range(k)]
    support = tuple(map(len, cohorts))
    if min(support) < 8:
        return None, {"partition": q, "support": support}
    changes = tuple(group[(len(group) - 1) // 2] for group in cohorts)
    wire = b"".join(difference_wire(actual - clipped(previous + changes[q[history]]))
                    for history, previous, actual, _ in rows)
    header_cost = paid_table_size(changes)
    marginal = Counter(wire)
    cond, groups, bins = conditional_entropy(wire)
    result = {"partition": q, "classes": k, "support": support, "increments": changes, "transitions": table,
              "initial_state": q[terminal], "model_bytes": header_cost,
              "prefix_residual_bytes": len(wire), "prefix_residual_sha256": sha(wire),
              "prefix_paid_bytes": header_cost + len(ENTROPY._deflate(wire)),
              "order0": header_cost * 2048 + symbol_entropy(marginal), "conditional": header_cost * 2048 + cond,
              "order0_work": (1, len(marginal)), "conditional_work": (groups, bins)}
    return result, None


def learner_records(prefix):
    rows = tuple(histories(prefix))
    terminal = fit_terminals(prefix)
    selected = []
    refused = []
    for q, table in grammar().items():
        candidate, refusal = fit_record(q, table, rows, terminal)
        if refusal is None:
            selected.append(candidate)
        else:
            refused.append(refusal)
    require(len(selected) + len(refused) == 152, "all quotient support decisions must be accounted")
    return selected, refused


def frame_bytes(frame, limit):
    require(len(frame) >= 5 and frame[:4] == ENTROPY.ZSTD_MAGIC and frame[4] & 7 == 0,
            "expected one canonical Zstandard frame without checksum or dictionary")
    api = ENTROPY._zstd()
    require(len(frame) <= api.ZSTD_compressBound(limit), "compressed frame exceeds a bounded standalone extent")
    content = api.ZSTD_getFrameContentSize
    content.restype = ctypes.c_uint64
    content.argtypes = (ctypes.c_char_p, ctypes.c_size_t)
    extent = content(frame, len(frame))
    require(extent <= limit, "entropy frame content size exceeds the bounded decoded stream")
    return ENTROPY._inflate(frame, extent)


MODES = {0: "delta_zstd", 1: "raw_zstd", 2: "raw_literal", 3: "model_split", 4: "fixed_split"}


def exact_read(stream, count):
    data = stream.read(count)
    require(len(data) == count, "truncated causal archive description")
    return data


def model_section(wire):
    source = io.BytesIO(wire)
    count, initial = exact_read(source, 2)
    require(1 <= count <= 9 and 0 <= initial < count, "invalid class count or initial state")
    width = (count - 1).bit_length()
    used_bits = 3 * count * width
    body = exact_read(source, (used_bits + 7) // 8)
    value = int.from_bytes(body, "little")
    require(value >> used_bits == 0, "transition high padding bits are nonzero")
    mask = (1 << width) - 1
    targets = tuple((value >> (index * width)) & mask for index in range(3 * count))
    require(all(target < count for target in targets), "transition target outside class register")
    increments = tuple(take_difference(source) for _ in range(count))
    require(source.read(1) == b"", "unexpected trailing model bytes")
    return {"class_count": count, "initial_state": initial, "transitions": targets, "increments": increments,
            "class_count_bytes": 1, "initial_state_bytes": 1, "transition_bytes": len(body),
            "padding_bits": len(body) * 8 - used_bits,
            "increment_bytes": sum(len(difference_wire(value)) for value in increments)}


def difference_decode(frame, count, previous=0, description=None):
    wire = frame_bytes(frame, 5 * count)
    stream = io.BytesIO(wire)
    current = description["initial_state"] if description else None
    decoded = []
    occupancy = Counter()
    for _ in range(count):
        prediction = clipped(previous + description["increments"][current]) if description else previous
        value = prediction + take_difference(stream)
        require(I32_MIN <= value <= I32_MAX, "causal decoder reconstructed a sample outside signed i32")
        if description:
            occupancy[current] += 1
            current = description["transitions"][3 * current + sign(value - previous)]
        decoded.append(value)
        previous = value
    require(stream.read(1) == b"", "decoded residual stream has extra data")
    return tuple(decoded), len(wire), occupancy


def decode(wire):
    require(HEADER.size <= len(wire) <= 64 * 1024, "archive extent outside bounds")
    magic, count, prefix_count, method, prefix_bytes, tail_bytes, checksum = HEADER.unpack_from(wire)
    require(magic == b"PSD1" and 1 <= count <= MAX_SAMPLES and method in MODES, "invalid magic, sample count or mode")
    split = method in (3, 4)
    if split:
        require(0 < prefix_count < count and prefix_bytes > 0 and tail_bytes > 0, "invalid split section cardinality")
    else:
        require(prefix_count == prefix_bytes == 0 and tail_bytes > 0, "unexpected prefix in full-stream archive")
    split_point = len(wire) - prefix_bytes - tail_bytes
    require(split_point >= HEADER.size, "serialized section lengths exceed archive extent")
    start_tail = split_point + prefix_bytes
    body = wire[start_tail:]
    metadata = wire[HEADER.size:split_point]
    description = model_section(metadata) if method == 3 else None
    require(description is not None or not metadata, "unexpected bytes before declared bodies")
    prefix_decoded = 0
    if split:
        prior, prefix_decoded, _ = difference_decode(wire[split_point:start_tail], prefix_count)
        suffix, residual_bytes, occupancy = difference_decode(body, count - prefix_count, prior[-1], description)
        words = prior + suffix
    elif method == 0:
        words, residual_bytes, occupancy = difference_decode(body, count)
    else:
        raw = body if method == 2 else frame_bytes(body, 4 * count)
        require(len(raw) == 4 * count, "raw payload byte length disagrees with archive count")
        words, residual_bytes, occupancy = samples(raw), len(raw), {}
    restored = sample_bytes(words)
    require(zlib.crc32(restored) == checksum, "restored source CRC differs")
    return restored, {"mode": MODES[method], "mode_id": method, "count": count, "prefix_count": prefix_count, "checksum": checksum,
                      "complete_bytes": len(wire), "header_bytes": HEADER.size, "model_bytes": len(metadata),
                      "prefix_bytes": prefix_bytes, "suffix_bytes": tail_bytes, "suffix_decoded_bytes": residual_bytes,
                      "prefix_decoded_bytes": prefix_decoded,
                      "source_sha256": sha(restored), "archive_sha256": sha(wire),
                      "model": description, "suffix_state_visits": dict(occupancy)}


def pack_table(transition, increments, initial):
    k = len(increments)
    width = (k - 1).bit_length()
    packed = sum(next_state << (i * width) for i, next_state in enumerate(transition))
    return bytes([k, initial]) + packed.to_bytes((len(transition) * width + 7) // 8, "little") + b"".join(
        difference_wire(value) for value in increments)


def build_synthetic(prefix, suffix, increments, transition, state):
    prefix_frame = ENTROPY._deflate(b"".join(difference_wire(b - a) for a, b in pairwise((0, *prefix))))
    previous = prefix[-1]
    current = state
    encoded = bytearray()
    for value in suffix:
        encoded.extend(difference_wire(value - clipped(previous + increments[current])))
        current = transition[3 * current + sign(value - previous)]
        previous = value
    suffix_frame = ENTROPY._deflate(bytes(encoded))
    header = HEADER.pack(b"PSD1", len(prefix) + len(suffix), len(prefix), 3, len(prefix_frame), len(suffix_frame),
                         zlib.crc32(sample_bytes(prefix + suffix)))
    return header + pack_table(transition, increments, state) + prefix_frame + suffix_frame


def negative(action, needle):
    try:
        action()
    except ValueError as error:
        require(needle in str(error), f"wrong rejection: {error}")
    else:
        raise ValueError("known malformed synthetic fixture was accepted")


def self_test():
    require(HEADER.size == 25 and len(grammar()) == 152 and len(partition_generator()) == 21147,
            "independent wire header or complete structural grammar differs")
    extremes = (-DIFFERENCE_MAX, -1, 0, 1, DIFFERENCE_MAX)
    for x in extremes:
        require(take_difference(io.BytesIO(difference_wire(x))) == x, "signed integer boundary round trip differs")
    negative(lambda: take_difference(io.BytesIO(b"\x80\x00")), "noncanonical")
    negative(lambda: take_difference(io.BytesIO(b"\xff\xff\xff\xff\x7f")), "outside maximum")
    negative(lambda: take_difference(io.BytesIO(b"\x80" * 6)), "five bytes")
    prefix = (I32_MIN, I32_MAX, 0)
    tail = (0, I32_MIN, I32_MAX, 0)
    next_state = (0, 0, 1, 0, 1, 1)
    wire = build_synthetic(prefix, tail, (-100, 100), next_state, 1)
    restored, ledger = decode(wire)
    require(restored == sample_bytes(prefix + tail) and ledger["model"]["padding_bits"] == 2,
            "standalone synthetic extremes or paid padding incorrect")

    def mutate(index, pattern):
        return wire[:index] + bytes([wire[index] ^ pattern]) + wire[index + 1:]

    for index, change, why in ((0, 1, "invalid magic"), (HEADER.size + 1, 128, "initial state"),
                               (HEADER.size + 2, 128, "padding"), (21, 1, "source CRC")):
        negative(lambda: decode(mutate(index, change)), why)
    negative(lambda: model_section(pack_table((0, 1, 3, 0, 1, 0, 1, 1, 0), (1, 2, 3), 0)), "transition target")
    negative(lambda: decode(wire + b"\0"), "trailing model bytes")
    negative(lambda: difference_decode(ENTROPY._deflate(bytes(6)), 1), "content size")
    negative(lambda: difference_decode(ENTROPY._deflate(bytes(2)), 1), "extra data")
    require(symbol_entropy(Counter([1, 1])) == 0 and conditional_entropy(b"\x00\x01\x00\x01")[0] == 0,
            "synthetic deterministic entropy scores differ")
    return {"bell_partitions": 21147, "congruent_classes_up_to_six": len(grammar()),
            "exact_extreme_i32_restore": True, "canonical_varints_padding_transitions_limits_crc_checked": True}


WIRE_CONTROLS = ("fixed_split", "delta_zstd", "raw_zstd", "raw_literal")
FIXED_PARTITIONS = {"single_state": (0,) * 9, "last_sign": (0, 1, 2) * 3, "full_history": tuple(range(9))}
SEARCH = {"conditional16": ("conditional", 16), "order0_16": ("order0", 16),
          "conditional64": ("conditional", 64), "order0_64": ("order0", 64), "exhaustive": (None, 152)}
PLANTED = (0, 0, 1, 0, 0, 1, 0, 0, 2)


def json_shape(value):
    return json.loads(json.dumps(value))


def standard_model(model):
    return None if model is None else {key: model[key] for key in ("partition", "transitions", "increments", "support", "initial_state")}


def standalone_bytes(values, mode, model):
    if model:
        return build_synthetic(values[:PREFIX], values[PREFIX:], model["increments"], model["transitions"], model["initial_state"])
    kind = {name: key for key, name in MODES.items()}[mode]
    raw = sample_bytes(values)
    lead = b""
    count = 0
    if mode == "fixed_split":
        count = PREFIX
        lead = ENTROPY._deflate(b"".join(difference_wire(b - a) for a, b in pairwise((0, *values[:count]))))
        tail = ENTROPY._deflate(b"".join(difference_wire(b - a) for a, b in pairwise(values[count - 1:])))
    elif mode == "delta_zstd":
        tail = ENTROPY._deflate(b"".join(difference_wire(b - a) for a, b in pairwise((0, *values))))
    else:
        tail = ENTROPY._deflate(raw) if mode == "raw_zstd" else raw
    return HEADER.pack(b"PSD1", len(values), count, kind, len(lead), len(tail), zlib.crc32(raw)) + lead + tail


def audit_archive(path, receipt, original, values, mode, model=None):
    data = path.read_bytes()
    decoded, actual = decode(data)
    require(receipt["status"] == "exact" and decoded == original and data == standalone_bytes(values, mode, model),
            f"{mode} standalone bytes or exact full output differ")
    require(receipt["mode"] == actual["mode"] == mode and receipt["complete_bytes"] == actual["complete_bytes"]
            and receipt["archive_sha256"] == actual["archive_sha256"] and receipt["restored_sha256"] == actual["source_sha256"]
            and receipt["model"] == json_shape(standard_model(model)) and min(receipt["encode_ns"], receipt["decode_ns"]) >= 0,
            f"{mode} archive output and selected metadata do not match the receipt")
    table = actual["model"] or {}
    normalized = {"model_header_bytes": 2 if table else 0, "transition_bytes": table.get("transition_bytes", 0),
                  "transition_padding_bits": table.get("padding_bits", 0), "increment_bytes": table.get("increment_bytes", 0),
                  "mode": mode, "mode_id": actual["mode_id"], "samples": actual["count"], "prefix_count": actual["prefix_count"],
                  "header_bytes": actual["header_bytes"], "model_bytes": actual["model_bytes"], "prefix_bytes": actual["prefix_bytes"],
                  "suffix_bytes": actual["suffix_bytes"], "archive_bytes": actual["complete_bytes"],
                  "prefix_decoded_bytes": actual["prefix_decoded_bytes"], "suffix_decoded_bytes": actual["suffix_decoded_bytes"],
                  "archive_sha256": actual["archive_sha256"], "restored_sha256": actual["source_sha256"],
                  "states": table.get("class_count", 0), "initial_state": table.get("initial_state"),
                  "transitions": list(table.get("transitions", ())), "increments": list(table.get("increments", ())),
                  "original_crc32": actual["checksum"]}
    require(receipt["accounting"] == normalized, f"{mode} complete byte or serialized state accounting differs")
    require(sum(normalized[key] for key in ("header_bytes", "model_bytes", "prefix_bytes", "suffix_bytes"))
            == actual["complete_bytes"], "a complete archive section is unpaid")
    return {"exact_standalone": True, "complete_bytes": actual["complete_bytes"], "accounting": normalized,
            "paid_model": standard_model(model), "suffix_state_visits": actual["suffix_state_visits"]}


def search_check(method, budget, prefix, candidates, refusals, receipt):
    if method is None:
        ordered = candidates
        work = None
    else:
        ordered = sorted(candidates, key=lambda record: (record[method], record["classes"], record["partition"]))
        contexts, bins = (sum(component) for component in zip(*(c[method + "_work"] for c in ordered), strict=True))
        work = {"candidate_count": len(ordered), "residual_samples": len(prefix) * len(ordered),
                "residual_bytes": sum(c["prefix_residual_bytes"] for c in ordered),
                "context_count": contexts, "occupied_bins": bins, "log_terms": contexts + bins}
    admitted = ordered[:budget]
    require(admitted, "no eligible prefix model")
    winner = min(admitted, key=lambda candidate: (candidate["prefix_paid_bytes"], candidate["classes"], candidate["partition"]))
    search = receipt["search"]
    observed = {"ordering": method or "canonical_exhaustive", "budget": budget, "grammatical_candidates": 152,
                "prefix_samples": len(prefix), "pooled_observations": len(prefix) * 152, "eligible": len(ordered),
                "support_refusals": refusals, "rank_work": work,
                "ordered_partitions_sha256": sha(bytes(x for candidate in ordered for x in candidate["partition"])),
                "trials": [{"partition": c["partition"], "training_bytes": c["prefix_paid_bytes"]} for c in admitted],
                "training_bytes": winner["prefix_paid_bytes"]}
    if method:
        observed["proxy_trials"] = [{"partition": c["partition"], "score_units": c[method],
                                      "residual_units": c[method] - 2048 * c["model_bytes"],
                                      "metadata_bytes": c["model_bytes"], "residual_byte_count": c["prefix_residual_bytes"]}
                                     for c in admitted]
    durations = ("fit_ns", "rank_ns", "selection_ns")
    require({key: value for key, value in search.items() if key not in durations} == json_shape(observed)
            and all(search[k] >= 0 for k in durations), "registered prefix ordering, support, charged budget or paid trial cost differs")
    require(len(admitted) == min(budget, len(ordered)), "exact trial cap differs")
    return winner, {"budget": budget, "eligible": len(ordered), "support_refusals": len(refusals),
                    "paid_exact_trials": len(admitted), "ordered_partitions_sha256": observed["ordered_partitions_sha256"],
                    "selected_training_bytes": winner["prefix_paid_bytes"],
                    "prefix_residual_sha256": winner["prefix_residual_sha256"], "rank_work": work}


def member(path, words, receipt):
    began = perf_counter_ns()
    original = sample_bytes(words)
    prefix = words[:PREFIX]
    require(not receipt["failures"] and receipt["source_sha256"] == sha(original)
            and receipt["prefix_sha256"] == sha(sample_bytes(prefix)) and receipt["samples"] == len(words)
            and receipt["prefix_samples"] == PREFIX and 0 < receipt["peak_rss_bytes"] <= RSS_LIMIT
            and 0 < receipt["elapsed_ns"] <= WALL_NS, "primary member source, scope, failures or resource limit differs")
    require(set(receipt["arms"]) == set(WIRE_CONTROLS) | set(FIXED_PARTITIONS) | set(SEARCH), "unregistered member arms")
    models, refusals = learner_records(prefix)
    observations = tuple(histories(prefix))
    terminal = fit_terminals(prefix)
    entries = {}
    for name, arm in receipt["arms"].items():
        archive = path / f"{name}.psd1"
        if name in WIRE_CONTROLS:
            entries[name] = audit_archive(archive, arm, original, words, name)
            continue
        if name in FIXED_PARTITIONS:
            partition = FIXED_PARTITIONS[name]
            model, refusal = fit_record(partition, transitions(partition), observations, terminal)
            if refusal is not None:
                expect = {"status": "refused", "reason": "minimum-prefix-support", "candidate": json_shape(refusal)}
                require({key: value for key, value in arm.items() if key != "fit_ns"} == expect
                        and arm["fit_ns"] >= 0 and not archive.exists(), "fixed-control support or absence of archive differs")
                entries[name] = expect
                continue
            require(arm["search"]["training_bytes"] == model["prefix_paid_bytes"] and arm["search"]["fit_ns"] >= 0,
                    "fixed-control paid training bytes or time differs")
            search = {"selected_training_bytes": model["prefix_paid_bytes"]}
        else:
            model, search = search_check(*SEARCH[name], prefix, models, refusals, arm)
        entries[name] = {**audit_archive(archive, arm, original, words, "model_split", model), "search": search,
                         "matches_planted_canonical_partition": model["partition"] == PLANTED}
    require({p.name for p in path.iterdir()} == {f"{name}.psd1" for name in entries if entries[name].get("exact_standalone")},
            "scratch has missing or extra modeled arrays")
    groups = tuple(histories(words))
    coverage = {"prefix": [sum(PLANTED[history] == state for history, *_ in groups[:PREFIX]) for state in range(3)],
                "suffix": [sum(PLANTED[history] == state for history, *_ in groups[PREFIX:]) for state in range(3)]}
    elapsed = perf_counter_ns() - began
    require(elapsed <= WALL_NS, "individual independent member audit exceeded wall cap")
    return {"source_sha256": sha(original), "verified_prefix_sha256": sha(sample_bytes(prefix)), "arms": entries,
            "registered_partition_eligibility": len(models), "registered_partition_support_refusals": len(refusals),
            "planted_rule_history_coverage": coverage, "independent_wall_ns": elapsed}


def outcomes(members):
    results = {}
    for type_name in ("structured", "null"):
        group = {key: value for key, value in members.items() if key.endswith("-" + type_name)}
        per_member = {}
        for key, passage in group.items():
            arms = passage["arms"]
            conventional = min(arms[name]["complete_bytes"] for name in ("delta_zstd", "raw_zstd", "raw_literal"))
            comparisons = {
                "conditional16_minus_order0_16": ("conditional16", "order0_16"),
                "conditional64_minus_order0_64": ("conditional64", "order0_64"),
                "conditional16_minus_exhaustive": ("conditional16", "exhaustive"),
                "conditional64_minus_exhaustive": ("conditional64", "exhaustive"),
                "order0_16_minus_exhaustive": ("order0_16", "exhaustive"),
                "order0_64_minus_exhaustive": ("order0_64", "exhaustive"),
            }
            differences = {label: arms[method]["complete_bytes"] - arms[comp]["complete_bytes"]
                           for label, (method, comp) in comparisons.items()}
            for method in SEARCH:
                differences[f"{method}_minus_acquisition_off"] = arms[method]["complete_bytes"] - arms["fixed_split"]["complete_bytes"]
                differences[f"{method}_minus_strongest_whole_stream_conventional"] = arms[method]["complete_bytes"] - conventional
            per_member[key] = differences
        results[type_name] = {"per_member_signed_candidate_minus_comparison_bytes": per_member,
                              "scored": len(group), "failed_or_unverified": len(SEEDS) - len(group),
                              "engine_specific_bytes": None}
        if group:
            labels = next(iter(per_member.values()))
            contrast = {}
            for label in labels:
                deltas = [m[label] for m in per_member.values()]
                contrast[label] = {"wins": sum(v < 0 for v in deltas), "ties": deltas.count(0),
                                   "losses": sum(v > 0 for v in deltas), "signed_bytes_total": sum(deltas)}
            results[type_name]["contrast_summary"] = contrast
            results[type_name]["exact_planted_partition_matches"] = {
                method: sum(m["arms"][method]["matches_planted_canonical_partition"] for m in group.values()) for method in SEARCH
            }
    return results


def checked_commit(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact signed revision")
    for path in (HERE / "PROTOCOL.md", HERE / "independent.py", REFERENCE):
        name = path.relative_to(HERE.parent.parent)
        committed = subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=HERE)
        require(committed == path.read_bytes(), f"{name} differs from exact freeze")
    spec = importlib.util.spec_from_file_location("compress012_registered_primary", HERE / "run.py")
    primary = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(primary)
    digest = sha((HERE / "PROTOCOL.md").read_bytes())
    require(primary.assert_frozen(revision) == digest, "primary protocol does not match independent read")
    return digest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    cli.add_argument("--frozen-commit")
    cli.add_argument("--scratch", type=Path)
    cli.add_argument("--primary", type=Path)
    cli.add_argument("--receipt", type=Path)
    args = cli.parse_args()
    if args.self_test:
        print(json.dumps(self_test(), indent=2))
        return
    if not all((args.frozen_commit, args.scratch, args.primary, args.receipt)):
        cli.error("verification requires the exact freeze, scored scratch, primary and independent receipts")
    output = {"frozen_commit": args.frozen_commit, "synthetic_only": True, "engine_execution": False,
              "members": {}, "failures": []}
    try:
        require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                "independent verifier requires the registered Python runtime")
        output["protocol_sha256"] = checked_commit(args.frozen_commit)
        output["unrelated_synthetic_decoder_controls"] = self_test()
        raw = args.primary.read_bytes()
        primary = json.loads(raw)
        output["primary_receipt_sha256"] = sha(raw)
        output["primary_failures"] = primary["failures"]
        require(primary["frozen_commit"] == args.frozen_commit and primary["protocol_sha256"] == output["protocol_sha256"]
                and primary["synthetic_only"] and not primary["engine_execution"] and primary["zstandard"] == "1.5.7"
                and 0 < primary["peak_rss_bytes"] <= RSS_LIMIT and 0 <= primary["grammar_prepare_ns"] <= WALL_NS,
                "primary scope, exact privacy/engine flags, resource, code or entropy pin differs")
        names = {f"{seed}-{kind}" for seed in SEEDS for kind in ("structured", "null")}
        require(set(primary["members"]).issubset(names) and {path.name for path in args.scratch.iterdir()}.issubset(names),
                "primary consumed an unregistered synthetic member")
        for seed in SEEDS:
            for name, words in fixture(seed).items():
                try:
                    output["members"][name] = member(args.scratch / name, words, primary["members"][name])
                except (KeyError, OSError, TypeError, ValueError, struct.error) as error:
                    output["failures"].append({"member": name, "reason": str(error)})
    except (KeyError, OSError, TypeError, ValueError, struct.error, subprocess.SubprocessError) as error:
        output["failures"].append({"stage": "preflight", "reason": str(error)})
    output["cohorts"] = outcomes(output["members"])
    output["independent_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if output["independent_peak_rss_bytes"] > RSS_LIMIT:
        output["failures"].append({"stage": "resources", "reason": "independent RSS exceeded 64 MiB"})
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(output, indent=2) + "\n")
    print(f"{len(output['members'])} independently verified synthetic members, {len(output['failures'])} failures")
    if output["failures"] or output.get("primary_failures"):
        sys.exit(1)


if __name__ == "__main__":
    main()
