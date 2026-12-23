"""Standalone PSD1 decoder and exact paid-cost helpers."""

import ctypes
import hashlib
import importlib.util
from itertools import islice
from pathlib import Path
import struct
from typing import NamedTuple
import zlib

MAGIC = b"PSD1"
HEADER = struct.Struct("<4sIIBIII")
WORD = struct.Struct("<i")
MODES = {"delta_zstd": 0, "raw_zstd": 1, "raw_literal": 2, "model_split": 3, "fixed_split": 4}
MODE_NAMES = {value: key for key, value in MODES.items()}
MAX_SAMPLES = 4096
MAX_STATES = 9
MAX_ARCHIVE_BYTES = 64 * 1024
MAX_INTEGER_BYTES = 5
I32_MIN = -(1 << 31)
I32_MAX = (1 << 31) - 1
MAX_SIGNED_VALUE = (1 << 32) - 1
ZSTD_VERSION = "1.5.7"
ZSTD_LEVEL = 3
ZSTD_BACKEND = Path(__file__).resolve().parents[1] / "soul-compress-002/paid-residual/independent.py"

_spec = importlib.util.spec_from_file_location("compress012_zstd_adapter", ZSTD_BACKEND)
_backend = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_backend)


class WireModel(NamedTuple):
    transitions: tuple[int, ...]
    increments: tuple[int, ...]
    initial_state: int


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _samples(values):
    words = tuple(islice(values, MAX_SAMPLES + 1))
    require(1 <= len(words) <= MAX_SAMPLES, "invalid PSD1 sample count")
    require(all(type(value) is int and I32_MIN <= value <= I32_MAX for value in words),
            "PSD1 samples must be signed i32 words")
    return words


def _i32_bytes(words):
    return b"".join(WORD.pack(word) for word in words)


def _i32_words(data, count):
    require(len(data) == WORD.size * count, "wrong raw i32 byte count")
    return tuple(value for (value,) in WORD.iter_unpack(data))


def _sign(value):
    return (value > 0) - (value < 0) + 1


def _clip_i32(value):
    return min(I32_MAX, max(I32_MIN, value))


def encode_integer(value):
    require(type(value) is int and -MAX_SIGNED_VALUE <= value <= MAX_SIGNED_VALUE,
            "PSD1 signed integer exceeds i32 difference bounds")
    folded = 2 * value if value >= 0 else -2 * value - 1
    data = bytearray()
    while folded >= 128:
        data.append((folded & 127) | 128)
        folded >>= 7
    data.append(folded)
    return bytes(data)


def decode_integer(data, start=0):
    require(type(start) is int and 0 <= start <= len(data), "invalid PSD1 integer start")
    folded = 0
    pos = start
    for index in range(MAX_INTEGER_BYTES):
        require(pos < len(data), "truncated PSD1 signed integer")
        byte = data[pos]
        pos += 1
        folded |= (byte & 127) << (index * 7)
        if byte < 128:
            require(index == 0 or byte != 0, "noncanonical PSD1 signed integer")
            value = -(folded // 2) - 1 if folded & 1 else folded // 2
            require(-MAX_SIGNED_VALUE <= value <= MAX_SIGNED_VALUE, "PSD1 signed integer overflow")
            return value, pos
    raise ValueError("PSD1 signed integer exceeds five bytes")


def _pack_transitions(transitions, width):
    packed = 0
    for index, target in enumerate(transitions):
        packed |= target << (index * width)
    return packed.to_bytes((len(transitions) * width + 7) // 8, "little")


def serialize_model(transitions, increments, initial_state):
    transitions = tuple(islice(transitions, 3 * MAX_STATES + 1))
    increments = tuple(islice(increments, MAX_STATES + 1))
    states = len(increments)
    require(1 <= states <= MAX_STATES, "invalid PSD1 state count")
    require(type(initial_state) is int and 0 <= initial_state < states, "invalid PSD1 initial state")
    require(len(transitions) == 3 * states
            and all(type(target) is int and 0 <= target < states for target in transitions),
            "invalid PSD1 transition target or count")
    width = (states - 1).bit_length()
    return bytes((states, initial_state)) + _pack_transitions(transitions, width) + b"".join(map(encode_integer, increments))


def _parse_model(data):
    require(len(data) >= 2, "truncated PSD1 model header")
    states, initial = data[:2]
    require(1 <= states <= MAX_STATES and initial < states, "invalid PSD1 state count or initial state")
    width = (states - 1).bit_length()
    placed_bits = 3 * states * width
    packed_bytes = (placed_bits + 7) // 8
    increment_start = 2 + packed_bytes
    require(increment_start + states <= len(data) <= increment_start + MAX_INTEGER_BYTES * states,
            "invalid PSD1 model extent")
    packed = int.from_bytes(data[2:increment_start], "little")
    require(packed >> placed_bits == 0, "nonzero PSD1 transition padding")
    mask = (1 << width) - 1
    transitions = tuple((packed >> (i * width)) & mask for i in range(states * 3))
    require(all(target < states for target in transitions), "invalid PSD1 transition target")
    increments = []
    cursor = increment_start
    for _ in range(states):
        value, cursor = decode_integer(data, cursor)
        increments.append(value)
    require(cursor == len(data), "trailing PSD1 model bytes")
    return WireModel(transitions, tuple(increments), initial), {
        "model_header_bytes": 2, "transition_bytes": packed_bytes,
        "transition_padding_bits": packed_bytes * 8 - placed_bits, "increment_bytes": cursor - increment_start,
    }


def compress_frame(data):
    require(isinstance(data, bytes) and 1 <= len(data) <= MAX_INTEGER_BYTES * MAX_SAMPLES,
            "invalid PSD1 Zstandard input extent")
    return _backend._deflate(data)


def _decompress_frame(frame, minimum, maximum):
    require(len(frame) >= 5 and frame.startswith(_backend.ZSTD_MAGIC) and frame[4] & 7 == 0,
            "expected regular PSD1 Zstandard frame without dictionary or checksum")
    library = _backend._zstd()
    require(len(frame) <= library.ZSTD_compressBound(maximum), "PSD1 Zstandard compressed extent exceeds bound")
    content_size = library.ZSTD_getFrameContentSize
    content_size.argtypes = ctypes.c_char_p, ctypes.c_size_t
    content_size.restype = ctypes.c_ulonglong
    decoded = content_size(frame, len(frame))
    require(minimum <= decoded <= maximum, "PSD1 Zstandard content size missing or outside bounds")
    return _backend._inflate(frame, decoded)


def _residual_bytes(samples, previous, model=None, state=None):
    result = bytearray()
    for word in samples:
        prediction = previous if model is None else _clip_i32(previous + model.increments[state])
        result.extend(encode_integer(word - prediction))
        if model is not None:
            state = model.transitions[3 * state + _sign(word - previous)]
        previous = word
    return bytes(result)


def _restore_residuals(data, count, previous, model=None):
    result = []
    state = model.initial_state if model is not None else None
    cursor = 0
    for _ in range(count):
        residual, cursor = decode_integer(data, cursor)
        prediction = previous if model is None else _clip_i32(previous + model.increments[state])
        word = prediction + residual
        require(I32_MIN <= word <= I32_MAX, "restored PSD1 sample exceeds signed i32")
        result.append(word)
        if model is not None:
            state = model.transitions[3 * state + _sign(word - previous)]
        previous = word
    require(cursor == len(data), "trailing PSD1 residual bytes")
    return tuple(result)


def _suffix_state(prefix, model):
    partition = model.partition
    require(len(partition) == 9 and all(type(state) is int and 0 <= state < len(model.increments)
                                       for state in partition),
            "PSD1 source model requires nine valid history labels")
    last = _sign(prefix[-1] - (prefix[-2] if len(prefix) > 1 else 0))
    earlier = _sign(prefix[-2] - (prefix[-3] if len(prefix) > 2 else 0)) if len(prefix) > 1 else 1
    return partition[3 * earlier + last]


def model_cost(model):
    return len(serialize_model(model.transitions, model.increments, model.initial_state))


def training_cost(prefix, model):
    words = _samples(prefix)
    require(_suffix_state(words, model) == model.initial_state, "PSD1 model state disagrees with training prefix")
    paid = model_cost(model)
    residuals = _residual_bytes(words, 0, model, model.partition[4])
    return paid + len(compress_frame(residuals))


def encode(samples, mode, *, prefix_count=0, model=None):
    words = _samples(samples)
    require(mode in MODES, "unknown PSD1 mode")
    split = mode in ("model_split", "fixed_split")
    require(type(prefix_count) is int and (0 < prefix_count < len(words) if split else prefix_count == 0),
            "invalid PSD1 prefix count")
    require((model is not None) == (mode == "model_split"), "wrong PSD1 model presence")
    raw = _i32_bytes(words)
    model_data = prefix_frame = b""
    if mode == "raw_literal":
        suffix_frame = raw
    elif mode == "raw_zstd":
        suffix_frame = compress_frame(raw)
    else:
        prefix = words[:prefix_count]
        if split:
            prefix_frame = compress_frame(_residual_bytes(prefix, 0))
        state = None
        if model is not None:
            state = _suffix_state(prefix, model)
            require(state == model.initial_state, "PSD1 model state disagrees with supplied prefix")
            model_data = serialize_model(model.transitions, model.increments, state)
        suffix = _residual_bytes(words[prefix_count:], prefix[-1] if prefix else 0, model, state)
        suffix_frame = compress_frame(suffix)
    blob = HEADER.pack(MAGIC, len(words), prefix_count, MODES[mode], len(prefix_frame), len(suffix_frame), zlib.crc32(raw))
    blob += model_data + prefix_frame + suffix_frame
    require(len(blob) <= MAX_ARCHIVE_BYTES, "PSD1 archive exceeds cap")
    return blob


def _decode(blob):
    require(isinstance(blob, bytes) and HEADER.size <= len(blob) <= MAX_ARCHIVE_BYTES,
            "invalid PSD1 archive extent")
    magic, count, prefix_count, mode_id, prefix_bytes, suffix_bytes, crc = HEADER.unpack_from(blob)
    require(magic == MAGIC and 1 <= count <= MAX_SAMPLES and mode_id in MODE_NAMES,
            "invalid PSD1 header")
    mode = MODE_NAMES[mode_id]
    split = mode in ("model_split", "fixed_split")
    require((0 < prefix_count < count and prefix_bytes > 0) if split else (prefix_count == prefix_bytes == 0),
            "invalid PSD1 prefix count or extent")
    require(suffix_bytes > 0 and prefix_bytes + suffix_bytes <= len(blob) - HEADER.size,
            "invalid PSD1 body extent")
    prefix_start = len(blob) - prefix_bytes - suffix_bytes
    suffix_start = len(blob) - suffix_bytes
    model_bytes = prefix_start - HEADER.size
    model = None
    charges = {"model_header_bytes": 0, "transition_bytes": 0, "transition_padding_bits": 0, "increment_bytes": 0}
    if mode == "model_split":
        model, charges = _parse_model(blob[HEADER.size:prefix_start])
    else:
        require(model_bytes == 0, "unexpected PSD1 model bytes")
    prefix_frame = blob[prefix_start:suffix_start]
    suffix_frame = blob[suffix_start:]
    prefix_raw = b""
    if mode == "raw_literal":
        suffix_raw = suffix_frame
        restored = _i32_words(suffix_raw, count)
    elif mode == "raw_zstd":
        suffix_raw = _decompress_frame(suffix_frame, WORD.size * count, WORD.size * count)
        restored = _i32_words(suffix_raw, count)
    else:
        prefix = ()
        if split:
            prefix_raw = _decompress_frame(prefix_frame, prefix_count, prefix_count * MAX_INTEGER_BYTES)
            prefix = _restore_residuals(prefix_raw, prefix_count, 0)
        suffix_count = count - prefix_count
        suffix_raw = _decompress_frame(suffix_frame, suffix_count, suffix_count * MAX_INTEGER_BYTES)
        restored = prefix + _restore_residuals(suffix_raw, suffix_count, prefix[-1] if prefix else 0, model)
    raw = _i32_bytes(restored)
    require(zlib.crc32(raw) == crc, "PSD1 restored CRC mismatch")
    return restored, {
        **charges, "mode": mode, "mode_id": mode_id, "samples": count, "prefix_count": prefix_count,
        "header_bytes": HEADER.size, "model_bytes": model_bytes, "prefix_bytes": prefix_bytes,
        "suffix_bytes": suffix_bytes, "archive_bytes": len(blob),
        "prefix_decoded_bytes": len(prefix_raw), "suffix_decoded_bytes": len(suffix_raw),
        "archive_sha256": hashlib.sha256(blob).hexdigest(), "restored_sha256": hashlib.sha256(raw).hexdigest(),
        "states": len(model.increments) if model is not None else 0,
        "initial_state": model.initial_state if model is not None else None,
        "transitions": list(model.transitions) if model is not None else [],
        "increments": list(model.increments) if model is not None else [],
        "original_crc32": crc,
    }


def decode(blob):
    return _decode(blob)[0]


def audit(blob):
    return _decode(blob)[1]
