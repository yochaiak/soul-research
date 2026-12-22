"""Independent reader and finite-difference oracle for the frozen RPR1 trial."""

import argparse
import ctypes
import ctypes.util
import functools
import json
import os
from pathlib import Path
import shutil
import struct
import zlib


HEADER = struct.Struct("<4sII")
BLOCK_HEADER = struct.Struct("<BH")
LIMIT = 4096
BLOCK = 64
WORD_MASK = (1 << 32) - 1
MISSING = -(1 << 31)
ZSTD_VERSION = 10507
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"
WIDTH = {0: 0, 1: 0, 2: 0, 3: 2, 4: 3}
ARMS = {"literal": 0, "delta": 1, "delta2": 2, "engine": 4, "conventional": 4,
        "force-quadratic": 4}


@functools.lru_cache(maxsize=1)
def _zstd():
    override = os.environ.get("SOUL_ZSTD_LIB")
    binary = shutil.which("zstd")
    sibling = Path(binary).resolve().parent.parent / "lib" if binary else None
    candidates = ([override] if override else
                  ([str(sibling / "libzstd.dylib"), str(sibling / "libzstd.so.1")]
                   if sibling else []) + [ctypes.util.find_library("zstd")])
    failures = []
    for path in filter(None, candidates):
        try:
            library = ctypes.CDLL(path)
        except OSError as error:
            failures.append(str(error))
            continue
        library.ZSTD_versionNumber.restype = ctypes.c_uint
        version = library.ZSTD_versionNumber()
        if version != ZSTD_VERSION:
            failures.append(f"{path} reports version {version}")
            continue
        byte_string = ctypes.c_char_p
        size = ctypes.c_size_t
        buffer = ctypes.c_void_p
        signatures = (
            ("ZSTD_compressBound", size, (size,)),
            ("ZSTD_compress", size, (buffer, size, byte_string, size, ctypes.c_int)),
            ("ZSTD_decompress", size, (buffer, size, byte_string, size)),
            ("ZSTD_findFrameCompressedSize", size, (byte_string, size)),
            ("ZSTD_getDictID_fromFrame", ctypes.c_uint, (byte_string, size)),
            ("ZSTD_isError", ctypes.c_uint, (size,)),
            ("ZSTD_getErrorName", byte_string, (size,)),
        )
        for name, restype, argtypes in signatures:
            function = getattr(library, name)
            function.restype = restype
            function.argtypes = argtypes
        return library
    raise RuntimeError("Require libzstd 1.5.7; set SOUL_ZSTD_LIB to its path. " + "; ".join(failures))


def _checked(library, result):
    if library.ZSTD_isError(result):
        raise ValueError(library.ZSTD_getErrorName(result).decode())
    return result


def _deflate(data):
    library = _zstd()
    buffer = ctypes.create_string_buffer(library.ZSTD_compressBound(len(data)))
    written = _checked(library, library.ZSTD_compress(buffer, len(buffer), data, len(data), 3))
    return buffer.raw[:written]


def _inflate(frame, expected):
    library = _zstd()
    if not frame.startswith(ZSTD_MAGIC):
        raise ValueError("Expected a regular Zstandard frame")
    size = _checked(library, library.ZSTD_findFrameCompressedSize(frame, len(frame)))
    if size != len(frame):
        raise ValueError("Unexpected data after the Zstandard frame")
    if library.ZSTD_getDictID_fromFrame(frame, len(frame)):
        raise ValueError("Dictionary frames are outside the protocol")
    buffer = ctypes.create_string_buffer(expected)
    written = _checked(library, library.ZSTD_decompress(buffer, expected, frame, len(frame)))
    if written != expected:
        raise ValueError("Wrong residual byte count")
    return buffer.raw


def _predict(mode, coefficients, index, previous, earlier):
    if mode == 1:
        return previous
    if mode == 2:
        return 2 * previous - earlier
    initial, slope, *higher = coefficients
    curvature = higher[0] if higher else 0
    return initial + slope * index + curvature * index * (index - 1) // 2


def _read(archive):
    if len(archive) < HEADER.size:
        raise ValueError("Truncated RPR1 header")
    magic, count, checksum = HEADER.unpack_from(archive)
    if magic != b"RPR1" or count > LIMIT:
        raise ValueError("Invalid RPR1 header")
    cursor = HEADER.size
    restored = bytearray()
    details = []
    for block_start in range(0, count, BLOCK):
        words = min(BLOCK, count - block_start)
        if len(archive) - cursor < BLOCK_HEADER.size:
            raise ValueError("Truncated RPR1 block header")
        mode, payload_size = BLOCK_HEADER.unpack_from(archive, cursor)
        cursor += BLOCK_HEADER.size
        if mode not in WIDTH or len(archive) - cursor < payload_size:
            raise ValueError("Invalid or truncated RPR1 block")
        payload = archive[cursor:cursor + payload_size]
        cursor += payload_size
        model_bytes = 8 * WIDTH[mode]
        coefficients = ()
        if mode == 0:
            if payload_size != 4 * words:
                raise ValueError("Wrong literal byte count")
            restored.extend(payload)
        else:
            if payload_size <= model_bytes:
                raise ValueError("Missing RPR1 residual frame")
            coefficients = struct.unpack_from("<" + "q" * WIDTH[mode], payload)
            residuals = _inflate(payload[model_bytes:], 4 * words)
            previous = earlier = 0
            for index, (residual,) in enumerate(struct.iter_unpack("<I", residuals)):
                estimate = _predict(mode, coefficients, index, previous, earlier)
                unsigned = (residual + estimate) & WORD_MASK
                restored.extend(struct.pack("<I", unsigned))
                signed = unsigned if unsigned < (1 << 31) else unsigned - (1 << 32)
                earlier, previous = previous, signed
        details.append({"mode": mode, "coefficients": list(coefficients),
                        "framing_bytes": BLOCK_HEADER.size, "model_bytes": model_bytes,
                        "residual_frame_bytes": payload_size - model_bytes if mode else 0,
                        "literal_bytes": payload_size if not mode else 0})
    if cursor != len(archive):
        raise ValueError("Unexpected data after the last RPR1 block")
    if zlib.crc32(restored) != checksum:
        raise ValueError("RPR1 CRC mismatch")
    return bytes(restored), details


def decode(archive):
    """Restore exactly one complete RPR1 archive or raise ValueError."""
    return _read(archive)[0]


def _candidates(words):
    seen = set()
    for start in (0, 4, 8, 12):
        anchors = words[start:start + 4]
        if len(anchors) != 4 or MISSING in anchors:
            continue
        a, b, c, d = anchors
        step = b - a
        second = c - 2 * b + a
        local = []
        if c == b + step and d == c + step:
            local.append((3, (a - start * step, step)))
        if d - 2 * c + b == second:
            origin = a - start * step + (start * (start + 1) // 2) * second
            local.append((4, (origin, step - start * second, second)))
        for mode, model in local:
            if (mode, model) not in seen and all(-(1 << 63) <= term < (1 << 63) for term in model):
                seen.add((mode, model))
                yield start, mode, model


def _encode_candidate(words, mode, model):
    residuals = bytearray()
    previous = earlier = 0
    for index, word in enumerate(words):
        estimate = _predict(mode, model, index, previous, earlier)
        residuals.extend(struct.pack("<I", (word - estimate) & WORD_MASK))
        earlier, previous = previous, word
    coefficients = struct.pack("<" + "q" * len(model), *model)
    return coefficients + _deflate(bytes(residuals))


def _select(words, raw, arm):
    maximum = ARMS[arm]
    options = []
    if arm != "force-quadratic":
        options.append((len(raw), 0, 0, raw))
        for mode in range(1, min(maximum, 2) + 1):
            payload = _encode_candidate(words, mode, ())
            options.append((len(payload), mode, 0, payload))
    if maximum == 4:
        for start, mode, model in _candidates(words):
            if arm != "force-quadratic" or mode == 4:
                payload = _encode_candidate(words, mode, model)
                options.append((len(payload), mode, start, payload))
    if not options:
        raise ValueError("The forced quadratic diagnostic needs a model in every block")
    size, mode, _, payload = min(options)
    return BLOCK_HEADER.pack(mode, size) + payload


def encode_conventional(raw, arm="conventional"):
    """Encode a reference archive by evaluating independent exact finite differences."""
    if arm not in ARMS:
        raise ValueError(f"Unrecognized comparison arm {arm}")
    if len(raw) % 4 or len(raw) // 4 > LIMIT:
        raise ValueError("Expected at most 4096 complete i32 words")
    archive = bytearray(HEADER.pack(b"RPR1", len(raw) // 4, zlib.crc32(raw)))
    for start in range(0, len(raw), 4 * BLOCK):
        block = raw[start:start + 4 * BLOCK]
        words = [word for (word,) in struct.iter_unpack("<i", block)]
        archive.extend(_select(words, block, arm))
    return bytes(archive)


def _verify_trace(native, raw, blocks, arm, archive_size):
    if (native["arm"] != arm or native["zstandard_version"] != ZSTD_VERSION
            or native["input_bytes"] != len(raw) or native["archive_bytes"] != archive_size
            or native["header_bytes"] != HEADER.size or len(native["blocks"]) != len(blocks)):
        raise ValueError("Native trace and independent archive metadata differ")
    for index, (trace, block) in enumerate(zip(native["blocks"], blocks)):
        start = index * 4 * BLOCK
        words = [word for (word,) in struct.iter_unpack("<i", raw[start:start + 4 * BLOCK])]
        proposals = list(_candidates(words)) if ARMS[arm] == 4 else []
        attempted = (2 * sum(MISSING not in words[offset:offset + 4]
                             for offset in (0, 4, 8, 12) if offset + 4 <= len(words))
                     if ARMS[arm] == 4 else 0)
        observed = []
        for entry in trace["proposals"]:
            mode = entry["mode"]
            if mode in (3, 4) and entry["payload_bytes"] is not None:
                model = entry["coefficients"]
                terms = (model["initial"], model["first"], model["second"])
                if mode == 3 and terms[2]:
                    raise ValueError(f"Nonzero affine curvature at block {index}")
                observed.append((entry["anchor"], mode, terms[:WIDTH[mode]]))
        chosen_anchor = next((offset for offset, mode, model in proposals
                              if mode == block["mode"] and list(model) == block["coefficients"]), None)
        expected = (index, len(words), block["mode"], chosen_anchor,
                    block["framing_bytes"], block["model_bytes"], block["residual_frame_bytes"],
                    block["literal_bytes"], attempted, min(ARMS[arm], 2) + len(proposals))
        actual = tuple(trace[key] for key in (
            "index", "count", "selected_mode", "selected_anchor", "header_bytes",
            "model_bytes", "residual_frame_bytes", "literal_payload_bytes",
            "fit_attempts", "frame_evaluations",
        ))
        if observed != proposals or actual != expected:
            raise ValueError(f"Native trace and independent candidates differ at block {index}")


def verify(archive, raw, arm="conventional", *, trace=None):
    """Check exact reconstruction and matched wire bytes, with counted fields."""
    restored, blocks = _read(archive)
    if restored != raw:
        raise ValueError("Independent RPR1 restoration differs from the original bytes")
    expected = encode_conventional(raw, arm)
    if archive != expected:
        for offset, (actual_byte, expected_byte) in enumerate(zip(archive, expected)):
            if actual_byte != expected_byte:
                break
        else:
            offset = min(len(archive), len(expected))
        raise ValueError(f"Independent {arm} oracle differs at byte {offset}: "
                         f"archive length {len(archive)}, oracle length {len(expected)}")
    if trace is not None:
        _verify_trace(trace, raw, blocks, arm, len(archive))
    counts = {name: sum(block[name] for block in blocks)
              for name in ("framing_bytes", "model_bytes", "residual_frame_bytes", "literal_bytes")}
    counts["framing_bytes"] += HEADER.size
    return {"archive_bytes": len(archive), "complete_bytes_match": True,
            "restored_bytes_match": True, "trace_match": trace is not None,
            "accounting": counts, "blocks": blocks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    operations = parser.add_subparsers(dest="operation", required=True)
    check = operations.add_parser("verify")
    check.add_argument("archive", type=Path)
    check.add_argument("original", type=Path)
    check.add_argument("--arm", choices=ARMS, default="conventional")
    options = parser.parse_args()
    print(json.dumps(verify(options.archive.read_bytes(), options.original.read_bytes(), options.arm),
                     indent=2))


if __name__ == "__main__":
    main()
