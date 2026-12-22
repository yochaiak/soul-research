#!/usr/bin/env python3
"""Independent whole-file MLR1 parser and exact evidence verifier."""

import argparse
import bz2
import ctypes as c
from ctypes.util import find_library
from functools import cache
from collections import Counter
from fractions import Fraction
from math import lcm
from hashlib import sha1, sha256
import json
import lzma
from pathlib import Path
import re
import resource
import shutil
import struct
import subprocess
import sys
from time import perf_counter_ns, time_ns
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
HEADER = struct.Struct("<4sBBBBII")
MAX_SOURCE = 1 << 20
MAX_ARCHIVE = 2 << 20
WIDTHS = (0, 2, 3, 4, 8, 16, 32, 64)
IDENTITY = (0, 0, 0)
LAYOUTS = tuple((width, bits, delta) for width in WIDTHS for bits in range(2) for delta in range(2))
CODECS = dict(enumerate(("raw", "zstd_3", "zstd_19", "brotli_5", "brotli_11", "xz_6", "xz_9e",
                         "lzma_9e", "bzip2_9", "xz_delta16_6", "xz_delta3_6", "pnm_png_9")))
ENGINE_REVISION = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
ENGINE_SHA256 = "1e7946c01d9163f3133977f1d8aefcc305872ca3174af4f72d7a33096148a882"
ENGINE_SIZE = 473568
SPREAD = tuple(sum(((number >> bit) & 1) << (8 * bit) for bit in range(8))
               for number in range(256))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def bitmatrix(data):
    """Transpose bytes as LSB-first columns. Partial terminal tiles pass through."""
    result = bytearray()
    end = len(data) & ~7
    for first in range(0, end, 8):
        packed = 0
        for position in range(8):
            packed |= SPREAD[data[first + position]] << position
        result.extend(packed.to_bytes(8, "little"))
    result.extend(data[end:])
    return bytes(result)


def forward(data, layout):
    width, bits, delta = layout
    if width:
        columns = [data[column::width] for column in range(width)]
        data = b"".join(columns)
    if bits:
        data = bitmatrix(data)
    if delta:
        previous = 0
        differences = bytearray()
        for value in data:
            differences.append((value - previous) & 255)
            previous = value
        data = bytes(differences)
    return data


def invert(data, layout):
    width, bits, delta = layout
    if delta:
        restored = bytearray(len(data))
        predecessor = 0
        for position, value in enumerate(data):
            predecessor = (predecessor + value) & 255
            restored[position] = predecessor
        data = restored
    if bits:
        data = bitmatrix(data)
    if width:
        plain = bytearray(len(data))
        begin = 0
        quotient, remainder = divmod(len(data), width)
        for column in range(width):
            end = begin + quotient + (column < remainder)
            plain[column::width] = data[begin:end]
            begin = end
        data = plain
    return bytes(data)


def linked_library(executable, name):
    path = shutil.which(executable)
    libdir = Path(path).resolve().parents[1] / "lib" if path else None
    options = tuple(str(libdir / f"lib{name}{extension}") for extension in (".dylib", ".so.1")) if libdir else ()
    for option in (*options, find_library(name)):
        if option is not None:
            try:
                return c.CDLL(option)
            except OSError:
                pass
    raise RuntimeError(f"independent lib{name} not found")


@cache
def zstd_library():
    lib = linked_library("zstd", "zstd")
    signatures = {
        "ZSTD_versionNumber": ((), c.c_uint),
        "ZSTD_findFrameCompressedSize": ((c.c_void_p, c.c_size_t), c.c_size_t),
        "ZSTD_decompress": ((c.c_void_p, c.c_size_t, c.c_void_p, c.c_size_t), c.c_size_t),
        "ZSTD_getDictID_fromFrame": ((c.c_void_p, c.c_size_t), c.c_uint),
        "ZSTD_getFrameContentSize": ((c.c_void_p, c.c_size_t), c.c_ulonglong),
        "ZSTD_isError": ((c.c_size_t,), c.c_uint),
    }
    for name, (arguments, returns) in signatures.items():
        operation = getattr(lib, name)
        operation.argtypes = arguments
        operation.restype = returns
    require(lib.ZSTD_versionNumber() == 10507, "independent Zstandard version differs")
    return lib


def zstd_decode(data, size):
    lib = zstd_library()
    require(data.startswith(b"\x28\xb5\x2f\xfd") and len(data) >= 5 and
            data[4] & 4 and lib.ZSTD_getDictID_fromFrame(data, len(data)) == 0,
            "Zstandard native frame, CRC or dictionary flag differs")
    extent = lib.ZSTD_findFrameCompressedSize(data, len(data))
    require(not lib.ZSTD_isError(extent) and extent == len(data), "one complete Zstandard frame required")
    require(lib.ZSTD_getFrameContentSize(data, len(data)) == size, "Zstandard content length differs")
    window = size
    if not data[4] & (1 << 5):
        require(len(data) > 5, "missing Zstandard window descriptor")
        exponent = (data[5] >> 3) + 10
        window = (1 << exponent) + ((data[5] & 7) << (exponent - 3))
    require(window <= MAX_SOURCE, "Zstandard frame exceeds registered window")
    plain = c.create_string_buffer(size + 1)
    restored = lib.ZSTD_decompress(plain, size + 1, data, len(data))
    require(not lib.ZSTD_isError(restored) and restored == size, "Zstandard did not restore exact declared length")
    return plain.raw[:size]


@cache
def brotli_library():
    lib = linked_library("brotli", "brotlidec")
    octets, sizes = c.POINTER(c.c_uint8), c.POINTER(c.c_size_t)
    lib.BrotliDecoderCreateInstance.argtypes = (c.c_void_p, c.c_void_p, c.c_void_p)
    lib.BrotliDecoderCreateInstance.restype = c.c_void_p
    lib.BrotliDecoderDecompressStream.argtypes = (
        c.c_void_p, sizes, c.POINTER(octets), sizes, c.POINTER(octets), sizes,
    )
    lib.BrotliDecoderDecompressStream.restype = c.c_int
    lib.BrotliDecoderDestroyInstance.argtypes = (c.c_void_p,)
    lib.BrotliDecoderDestroyInstance.restype = None
    return lib


def brotli_decode(data, size):
    lib = brotli_library()
    state = lib.BrotliDecoderCreateInstance(None, None, None)
    require(state is not None, "independent Brotli decoder unavailable")
    try:
        source, destination = c.create_string_buffer(data), c.create_string_buffer(size + 1)
        src, dst = c.cast(source, c.POINTER(c.c_uint8)), c.cast(destination, c.POINTER(c.c_uint8))
        src_left, dst_left, written = c.c_size_t(len(data)), c.c_size_t(size + 1), c.c_size_t()
        status = lib.BrotliDecoderDecompressStream(
            state, c.byref(src_left), c.byref(src), c.byref(dst_left), c.byref(dst), c.byref(written),
        )
        require(status == 1 and src_left.value == 0 and written.value == size,
                "Brotli frame overlong, truncated, invalid or trailing")
        return destination.raw[:size]
    finally:
        lib.BrotliDecoderDestroyInstance(state)


def pnm_geometry(header):
    token = re.compile(rb"(?:(?:[ \t\r\n\v\f]+)|(?:#[^\r\n]*(?:\r\n|[\r\n])))*([^ \t\r\n\v\f#]+)")
    tokens = []
    position = 0
    for _ in range(4):
        match = token.match(header, position)
        require(match is not None, "PNM header lacks four ASCII fields")
        tokens.append(match.group(1))
        position = match.end()
    mode, x, y, depth = tokens
    require(header.startswith(mode) and mode in (b"P5", b"P6") and header[2] in b" \t\r\n\v\f" and
            all(number.isdigit() and len(number) <= 10 for number in (x, y, depth))
            and int(depth) == 255 and header[position:] in (b" ", b"\t", b"\n", b"\r", b"\r\n", b"\v", b"\f"),
            "unsupported exact PNM header")
    columns, rows = int(x), int(y)
    return columns, rows, 1 if mode == b"P5" else 3


def png_image(png, columns, rows, channels):
    require(png.startswith(b"\x89PNG\r\n\x1a\n"), "missing PNG signature")
    cursor = 8
    packed = bytearray()
    ended = False
    seen_image = False
    previous_field = None
    while cursor < len(png):
        require(cursor + 12 <= len(png), "truncated PNG chunk")
        count = int.from_bytes(png[cursor:cursor+4], "big")
        tail = cursor + 12 + count
        field = png[cursor+4:cursor+8]
        body = png[cursor+8:tail-4]
        require(tail <= len(png) and zlib.crc32(body, zlib.crc32(field)) == int.from_bytes(png[tail-4:tail], "big"),
                "invalid PNG extent or chunk CRC")
        if cursor == 8:
            require(field == b"IHDR" and count == 13, "PNG IHDR must be first")
            x, y, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", body)
            require((x, y, depth, color, compression, filtering, interlace) ==
                    (columns, rows, 8, 0 if channels == 1 else 2, 0, 0, 0), "PNG geometry or bit depth differs")
        elif field == b"IDAT":
            if seen_image:
                require(previous_field == b"IDAT", "PNG IDAT chunks are not consecutive")
            packed.extend(body)
            seen_image = True
        elif field == b"IEND":
            require(count == 0 and seen_image and tail == len(png), "PNG IEND or file extent differs")
            ended = True
        else:
            require(field[:1].islower(), "unsupported critical PNG field")
        if ended:
            break
        cursor = tail
        previous_field = field
    require(ended, "incomplete PNG")
    width = columns * channels
    encoded_size = rows * (1 + width)
    decoder = zlib.decompressobj()
    filtered = decoder.decompress(packed, max_length=encoded_size + 1)
    require(len(filtered) == encoded_size and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
            "PNG raster stream has wrong extent")
    pixels = bytearray()
    prev = bytes(width)
    for y in range(rows):
        first = y * (width + 1)
        method = filtered[first]
        require(method <= 4, "unknown PNG row predictor")
        row = bytearray(filtered[first+1:first+1+width])
        for x in range(width):
            left = row[x-channels] if x >= channels else 0
            up = prev[x]
            if method == 0:
                prediction = 0
            elif method == 1:
                prediction = left
            elif method == 2:
                prediction = up
            elif method == 3:
                prediction = (left + up) // 2
            else:
                upper_left = prev[x-channels] if x >= channels else 0
                p = left + up - upper_left
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - upper_left)
                prediction = left if pa <= min(pb, pc) else up if pb <= pc else upper_left
            row[x] = (row[x] + prediction) & 255
        pixels.extend(row)
        prev = row
    return bytes(pixels)


def pnm_png(data, size):
    header_size = int.from_bytes(data[:2], "little")
    require(0 < header_size <= 4096 and header_size < min(size, len(data) - 2), "invalid exact PNM header extent")
    header = data[2:2 + header_size]
    columns, rows, channels = pnm_geometry(header)
    require(columns > 0 and rows > 0 and len(header) + columns * rows * channels == size,
            "PNM geometry does not fill exact declared extent")
    return header + png_image(data[2 + header_size:], columns, rows, channels)


def xz_filter_check(data, stride):
    require(data.startswith(b"\xfd7zXZ\x00") and len(data) >= 25, "invalid XZ header")
    header = data[12:12 + (data[12] + 1) * 4]
    require(len(header) >= 8 and header[1] & 63 == 1, "XZ does not declare two filters")
    fields = iter(header[2:-4])

    def integer():
        val = 0
        for shift in range(0, 63, 7):
            b = next(fields, None)
            require(b is not None, "truncated XZ variable integer")
            val |= (b & 127) << shift
            if b < 128:
                require(shift == 0 or b != 0, "overlong XZ variable integer")
                return val
        raise ValueError("XZ variable integer exceeds bit bound")

    for bit in (64, 128):
        if header[1] & bit:
            integer()
    require(integer() == 3 and integer() == 1 and next(fields, None) == stride - 1,
            "native XZ predecessor distance differs")
    require(integer() == 33 and integer() == 1 and next(fields, None) == 22,
            "native XZ does not use the registered LZMA2 dictionary")


def decompress(codec, data, size):
    if codec == "pnm_png_9":
        return pnm_png(data, size)
    if codec == "raw":
        require(len(data) == size, "literal size differs")
        return data
    if codec.startswith("zstd_"):
        return zstd_decode(data, size)
    if codec.startswith("brotli_"):
        return brotli_decode(data, size)
    if codec.startswith("bzip2_"):
        decoder = bz2.BZ2Decompressor()
    elif codec.startswith(("xz_", "lzma_")):
        fmt = lzma.FORMAT_XZ if codec.startswith("xz_") else lzma.FORMAT_ALONE
        decoder = lzma.LZMADecompressor(format=fmt, memlimit=256 << 20)
    elif codec.startswith("gzip_"):
        decoder = zlib.decompressobj(wbits=31)
        result = decoder.decompress(data, max_length=size + 1)
        require(len(result) == size and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
                "gzip payload did not restore one exact member")
        return result
    else:
        raise ValueError(f"unrecognized native codec {codec}")
    result = decoder.decompress(data, max_length=size + 1)
    require(len(result) == size and decoder.eof and not decoder.unused_data,
            "native payload wrong size, truncated or trailing")
    if codec.startswith("xz_delta"):
        xz_filter_check(data, 3 if codec == "xz_delta3_6" else 16)
    if codec.startswith("xz_"):
        require(decoder.check == lzma.CHECK_CRC64, "XZ native integrity option differs")
    return result


def parse_archive(data, codecs):
    require(HEADER.size < len(data) <= MAX_ARCHIVE, "MLR1 archive extent outside bound")
    magic, codec_id, width, bits, delta, size, checksum = HEADER.unpack_from(data)
    require(magic == b"MLR1" and codec_id in codecs and width in WIDTHS and bits in (0, 1) and delta in (0, 1)
            and 0 < size <= MAX_SOURCE, "invalid MLR1 header")
    layout = (width, bits, delta)
    payload = data[HEADER.size:]
    require(codecs[codec_id] != "pnm_png_9" or layout == IDENTITY, "native PNM requires the identity layout")
    transformed = decompress(codecs[codec_id], payload, size)
    restored = invert(transformed, layout)
    require(len(restored) == size and zlib.crc32(restored) == checksum, "MLR1 exact extent or source CRC differs")
    return restored, {"codec_id": codec_id, "codec": codecs[codec_id], "layout": list(layout),
                      "header_bytes": HEADER.size, "payload_bytes": len(payload), "complete_bytes": len(data),
                      "source_bytes": size, "restored_sha256": digest(restored), "archive_sha256": digest(data),
                      "transformed_sha256": digest(transformed)}


def pilot_witness(data):
    """Recover the first four admitted edges without using the training module."""
    values = {}
    for consumed in range(1, len(data)):
        before, after = data[consumed-1:consumed+1]
        if before in values and values[before] != after:
            return consumed, None, "conflicting-repeat"
        values[before] = after
        if len(values) == 4:
            return consumed, [list(item) for item in values.items()], None
    return len(data) - 1, None, "insufficient-distinct"


def fit_lagrange(points):
    """Independent interpolation in the monomial basis and fourth-point check."""
    a = b = c0 = Fraction(0)
    for index, (x, y) in enumerate(points[:3]):
        p, q = [other[0] for j, other in enumerate(points[:3]) if j != index]
        weight = Fraction(y, (x - p) * (x - q))
        a += weight
        b -= (p + q) * weight
        c0 += p * q * weight
    verify_x, verify_y = points[3]
    if (a * verify_x + b) * verify_x + c0 != verify_y:
        return None, "inconsistent"
    scale = lcm(a.denominator, b.denominator, c0.denominator)
    return [int(a * scale), int(b * scale), int(c0 * scale), scale], None


@cache
def log_unit(count):
    return (count ** 256).bit_length() - 1


def entropy_q8(values):
    counts = Counter(values)
    total = sum(counts.values())
    return total * log_unit(total) - sum(n * log_unit(n) for n in counts.values())


def residual_proxy(sample, law):
    previous = sample[0]
    values = []
    for now in sample[1:]:
        prediction = previous
        if law is not None:
            a, b, constant, divisor = law
            prediction = min(255, max(0, (a * previous ** 2 + b * previous + constant) // divisor))
        values.append((now - prediction) % 256)
        previous = now
    return entropy_q8(values)


def nomination_witness(original, record):
    """Independently recover all layouts, attempts, proxies and all three rankings."""
    require(len(original) >= 4352, "development bytes below registered support")
    candidates, order0, eligible = [], [], 0
    for layout in LAYOUTS:
        data = forward(original, layout)[:4352]
        scored = data[256:]
        require(len(scored) == 4096, "development score extent differs")
        fallback = residual_proxy(scored, None)
        proposals = [(fallback, -1)]
        pilots = []
        for i in range(2):
            consumed, points, refusal = pilot_witness(data[i * 128:(i+1) * 128])
            law = score = None
            if points is not None:
                eligible += 1
                law, refusal = fit_lagrange(points)
            if law is not None:
                score = residual_proxy(scored, law)
                proposals.append((score, i))
            pilots.append({"consumed_pairs": consumed, "points": points, "refusal": refusal,
                           "law": law, "score_q8": score})
        best, index = min(proposals)
        candidates.append({"layout": list(layout), "fallback_score_q8": fallback,
                           "best_score_q8": best, "predictor": index, "pilots": pilots})
        order0.append({"layout": list(layout), "best_score_q8": entropy_q8(scored)})
    require(record["candidate_count"] == 32 and record["pilot_attempts"] == 64
            and record["eligible_pilots"] == eligible and record["proxy_pairs_per_layout"] == 4095
            and record["preparation_ns"] >= 0, "candidate, pilot or preparation bounds differ")

    def ranking(rows):
        return [w["layout"] for w in sorted(rows, key=lambda w: (w["best_score_q8"], w["layout"]))]

    oracle = ranking(candidates)
    for backend in ("engine", "direct"):
        witness = record[backend]
        require(witness["candidates"] == candidates and witness["ranked"] == oracle
                and witness["fit_ns"] >= 0 and witness["proxy_ns"] >= 0,
                f"{backend} candidate execution, fit or paid ranking differs")
        expected_engine = backend == "engine"
        require(witness["engine_revision"] == (ENGINE_REVISION if expected_engine else None)
                and witness["engine_binary_sha256"] == (ENGINE_SHA256 if expected_engine else None),
                "released Engine identity differs across arms")
        batches = witness["engine_batches"]
        require(bool(batches) == bool(expected_engine and eligible)
                and sum(x["fits"] for x in batches) == (eligible if expected_engine else 0)
                and all(0 < x["fits"] <= 80 and 0 < x["wall_ns"] <= 10_000_000_000
                        and 0 < x["peak_rss_bytes"] <= 1024**3 for x in batches),
                "actual released Engine execution count or resources differ")
    nominal_order0 = ranking(order0)
    require(record["order0"]["candidates"] == order0 and record["order0"]["ranked"] == nominal_order0
            and record["order0"]["proxy_ns"] >= 0, "marginal entropy ordering differs")
    return {"eligible_pilots": eligible, "engine": oracle, "direct": oracle, "order0": nominal_order0}


FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "sources.json", "run.py", "layout_wire.py", "whole_codecs.py",
    "nominate.py", "independent.py", "../soul-compress-013/external_codecs.py",
    "../soul-compress-013/external_engine.py", "../soul-compress-013/external-engine/Cargo.toml",
    "../soul-compress-013/external-engine/Cargo.lock", "../soul-compress-013/external-engine/src/main.rs",
)
NOMINATORS = ("engine", "direct", "order0")
CHOICES = (*NOMINATORS, "exhaustive", "engine_off")
CODEC_VERSIONS = {"zstd": "1.5.7", "brotli": "1.1.0", "xz": "5.8.4", "bzip2": "1.0.8", "ffmpeg": "8.1.1"}
RSS_BOUND = 128 << 20
ERRORS = (OSError, ValueError, TypeError, KeyError, ArithmeticError, RuntimeError, struct.error,
          zlib.error, lzma.LZMAError, subprocess.SubprocessError)


def read_file(path, expected_size):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == expected_size,
            f"data extent or file type differs for {path.name}")
    data = path.read_bytes()
    require(len(data) == expected_size, f"read size differs for {path.name}")
    return data


def check_freeze(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "a full Git revision is required")
    message = subprocess.check_output(("git", "show", "-s", "--format=%B", revision), cwd=ROOT, text=True)
    require("Signed-off-by: " in message, "frozen protocol commit has no DCO sign-off")
    for member in FROZEN:
        local = (HERE / member).resolve()
        name = local.relative_to(ROOT)
        frozen = subprocess.check_output(("git", "show", f"{revision}:{name}"), cwd=ROOT)
        require(local.read_bytes() == frozen, f"independent frozen dependency differs: {member}")
    protocol = digest((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [protocol, "PROTOCOL.md"], "protocol digest differs")
    return protocol, digest((HERE / "sources.json").read_bytes())


def identity_file(path, data_plan, claimed):
    size = data_plan["bytes"]
    require(0 < size <= MAX_SOURCE, "source outside registered size")
    data = read_file(path, size)
    fingerprint = digest(data)
    require(claimed["bytes"] == size and claimed["sha256"] == fingerprint
            and 0 < claimed["opened_unix_ns"] <= claimed["staged_unix_ns"],
            "primary source identity or chronology differs")
    if "git_blob" in data_plan:
        git = sha1(b"blob " + str(size).encode("ascii") + b"\0" + data, usedforsecurity=False)
        require(git.hexdigest() == data_plan["git_blob"], "source receipt does not match immutable Git blob")
    return data


def audit_archive(path, record, original, layout, codec, *, canonical_development=False):
    require(HEADER.size < record["complete_bytes"] <= MAX_ARCHIVE, "claimed archive outside extents")
    archived = read_file(path, record["complete_bytes"])
    restored, proof = parse_archive(archived, CODECS)
    require(restored == original and proof["layout"] == list(layout) and proof["codec"] == codec,
            "whole-file exact source, frozen layout or codec differs")
    for field in ("codec_id", "codec", "layout", "header_bytes", "payload_bytes", "complete_bytes", "archive_sha256"):
        require(record[field] == proof[field], f"primary archive {field} ledger differs")
    require(record["source_sha256"] == proof["restored_sha256"] and record["source_crc32"] == zlib.crc32(original)
            and record["header_bytes"] + record["payload_bytes"] == record["complete_bytes"],
            "primary CRC, source identity or paid ledger differs")
    for direction in ("encode", "decode"):
        total, child = record[f"{direction}_ns"], record[f"{direction}_child_ns"]
        peak = record[f"{direction}_child_rss_bytes"]
        require(0 < total <= 90 * 10**9 and 0 <= child <= total, "primary wall or measured child time invalid")
        if codec == "raw":
            require(child == peak == 0, "literal control recorded codec process resources")
        else:
            require(child > 0 and 0 < peak <= 1024**3, "codec child resource bound violated")
    if canonical_development:
        transformed = forward(original, layout)
        require(digest(transformed) == proof["transformed_sha256"], "independent stored development layout differs")
        regenerated = subprocess.check_output(("zstd", "-3", "-T1", "-M1MiB", "--check", "-q", "-c",
                                               f"--stream-size={len(transformed)}"),
                                              input=transformed, timeout=30)
        require(regenerated == archived[HEADER.size:], "independent native paid training trial differs")
    if codec == "pnm_png_9":
        packed_header = int.from_bytes(archived[HEADER.size:HEADER.size+2], "little")
        proof["native_payload_ledger"] = {"pnm_header_extent_bytes": 2, "pnm_header_bytes": packed_header,
                                          "native_png_bytes": proof["payload_bytes"] - 2 - packed_header}
    return proof


def layout_label(layout):
    return "-".join(map(str, layout))


def verify_development(plan, measured, scratch, lock):
    source_map = plan["development"]
    require(set(source_map) == set(measured["members"]) == set(lock["profiles"]), "development profile set differs")
    require({x.name for x in (scratch / "development").iterdir()} == {f"{x}.source" for x in source_map}
            and {x.name for x in (scratch / "development_archives").iterdir()} == set(source_map),
            "staged development source paths differ")
    require(not (scratch / "evaluation").exists() and not (scratch / "evaluation_archives").exists(),
            "evaluation files reached scratch before independent development approval")
    require(measured["engine"] == {"release": ENGINE_REVISION, "sha256": ENGINE_SHA256, "encoder_binary_bytes": ENGINE_SIZE},
            "primary released Engine build identity differs")
    engine_path = HERE.parent / "soul-compress-013/external-engine/target/release/compress013-engine"
    require(digest(read_file(engine_path, ENGINE_SIZE)) == ENGINE_SHA256, "independent local Engine build differs")
    output = {}
    for profile, data_plan in source_map.items():
        member = measured["members"][profile]
        require(0 < member["elapsed_ns"] <= 90 * 10**9 and 0 <= member["transform_ns"] <= member["elapsed_ns"]
                and 0 < member["peak_rss_bytes"] <= RSS_BOUND, "development receiver limits differ")
        original = identity_file(scratch / "development" / f"{profile}.source", data_plan, member["input"])
        require(member["input"]["staged_unix_ns"] <= lock["locked_unix_ns"], "development source staged after lock")
        ranked = nomination_witness(original, member["ranking"])
        archives = {}
        folder = scratch / "development_archives" / profile
        require(set(member["trials"]) == {layout_label(t) for t in LAYOUTS} and
                {x.name for x in folder.iterdir()} == {f"{layout_label(t)}.mlr1" for t in LAYOUTS},
                "all exact paid development layouts required")
        for layout in LAYOUTS:
            key = layout_label(layout)
            archives[key] = audit_archive(folder / f"{key}.mlr1", member["trials"][key], original,
                                          layout, "zstd_3", canonical_development=True)
        candidate_sets = {method: ranked[method][:8] for method in NOMINATORS}
        candidate_sets.update(exhaustive=[list(t) for t in LAYOUTS], engine_off=[list(IDENTITY)])
        choices = {}
        for method, options in candidate_sets.items():
            winner = min(options, key=lambda t: (archives[layout_label(t)]["complete_bytes"], t))
            choices[method] = {"layout": winner, "trials": options,
                               "development_bytes": archives[layout_label(winner)]["complete_bytes"]}
        require(choices == member["choices"], "bounded development trials or paid winner differ")
        require(lock["profiles"][profile] == {"input_sha256": digest(original),
                                             "layouts": {m: v["layout"] for m, v in choices.items()}},
                "locked layout or source digest differs")
        output[profile] = {"input": member["input"], "choices": choices, "rankings": ranked, "archives": archives}
    return output


def verify_evaluation(plan, measured, scratch, lock, development, failures):
    source_map = plan["evaluation"]
    require(set(measured["members"]) <= set(source_map), "unregistered evaluation cohort member")
    dev_digests = {v["input_sha256"] for v in lock["profiles"].values()}
    eval_start = measured["evaluation_started_unix_ns"]
    require(0 < lock["locked_unix_ns"] <= development["completed_unix_ns"] <= eval_start,
            "evaluation began before frozen lock and independent development review")
    require(measured["lock_sha256"] == development["lock_sha256"], "primary evaluation lock differs")
    output = {}
    for name, data_plan in source_map.items():
        try:
            member = measured["members"][name]
            require(member["profile"] == data_plan["profile"] and 0 < member["peak_rss_bytes"] <= RSS_BOUND,
                    "primary profile or Python receiver limit differs")
            original = identity_file(scratch / "evaluation" / f"{name}.source", data_plan, member["input"])
            require(digest(original) not in dev_digests and member["input"]["opened_unix_ns"] >= eval_start,
                    "staged evaluation file matches development or opened before locked evaluation")
            arms = {codec: (codec, IDENTITY) for codec in CODECS.values() if codec != "pnm_png_9" or data_plan["pnm"]}
            arms.update({arm: ("zstd_3", layout) for arm, layout in lock["profiles"][member["profile"]]["layouts"].items()})
            folder = scratch / "evaluation_archives" / name
            if {f"{arm}.mlr1" for arm in arms} != {x.name for x in folder.iterdir()} or set(member["arms"]) != set(arms):
                failures.append({"member": name, "reason": "evaluation exact archive membership differs"})
            audited = {}
            for arm, (codec, layout) in arms.items():
                try:
                    audited[arm] = audit_archive(folder / f"{arm}.mlr1", member["arms"][arm], original, layout, codec)
                except ERRORS as error:
                    failures.append({"member": name, "arm": arm, "reason": str(error)})
            record = {"input": member["input"], "archives": audited, "profile": member["profile"]}
            if set(audited) == set(arms):
                native = [codec for codec in CODECS.values() if codec in audited]
                costs = {method: proof["complete_bytes"] for method, proof in audited.items()}
                strongest = min(native, key=lambda method: (costs[method], method))
                record["comparison"] = {
                    "strongest_ordinary": strongest,
                    "complete_bytes": costs,
                    "engine_minus_direct": costs["engine"] - costs["direct"],
                    "engine_minus_order0": costs["engine"] - costs["order0"],
                    "engine_minus_off": costs["engine"] - costs["engine_off"],
                    "engine_minus_exhaustive": costs["engine"] - costs["exhaustive"],
                    "engine_minus_strongest": costs["engine"] - costs[strongest],
                }
            output[name] = record
        except ERRORS as error:
            failures.append({"member": name, "reason": str(error)})
    return output


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase", required=True, choices=("development", "evaluation"))
    cli.add_argument("--frozen-commit", required=True)
    cli.add_argument("--scratch", required=True, type=Path)
    cli.add_argument("--primary", required=True, type=Path)
    cli.add_argument("--receipt", required=True, type=Path)
    cli.add_argument("--lock-sha")
    cli.add_argument("--development-audit", type=Path)
    args = cli.parse_args()
    result = {"phase": args.phase, "frozen_commit": args.frozen_commit, "members": {}, "failures": []}
    started = perf_counter_ns()
    try:
        protocol, registry = check_freeze(args.frozen_commit)
        plan = json.loads((HERE / "sources.json").read_bytes())
        source = args.primary.read_bytes()
        measured = json.loads(source)
        lock_data = (args.scratch / "selection-lock.json").read_bytes()
        lock = json.loads(lock_data)
        keys = {"frozen_commit": args.frozen_commit, "protocol_sha256": protocol, "registry_sha256": registry}
        require(all(measured[key] == lock[key] == value for key, value in keys.items())
                and measured["phase"] == args.phase and measured["python"] == "3.11.13"
                and measured["codec_versions"] == CODEC_VERSIONS and measured["peak_rss_bytes"] <= RSS_BOUND,
                "primary and independent frozen receiver identities differ")
        result.update(keys, lock_sha256=digest(lock_data), primary_receipt_sha256=digest(source),
                      primary_failures=measured["failures"])
        if args.phase == "development":
            require(not result["primary_failures"] and lock["development_receipt_sha256"] == digest(source),
                    "development failure or parent receipt locked to different bytes")
            result["members"] = verify_development(plan, measured, args.scratch, lock)
        else:
            require(args.lock_sha == digest(lock_data) and args.development_audit is not None,
                    "named published lock and independent development receipt required")
            previous = args.development_audit.read_bytes()
            development = json.loads(previous)
            require(development["phase"] == "development" and not development["failures"]
                    and not development["primary_failures"] and development["exact_archives"] == 96
                    and development["lock_sha256"] == digest(lock_data)
                    and development["primary_receipt_sha256"] == lock["development_receipt_sha256"]
                    and all(development[key] == value for key, value in keys.items()),
                    "independent development prerequisite differs")
            result["development_audit_sha256"] = digest(previous)
            result["members"] = verify_evaluation(plan, measured, args.scratch, lock, development, result["failures"])
    except ERRORS as error:
        result["failures"].append({"stage": args.phase, "reason": str(error)})
    result["exact_archives"] = sum(len(member["archives"]) for member in result["members"].values())
    result["wall_ns"] = perf_counter_ns() - started
    result["completed_unix_ns"] = time_ns()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["peak_rss_bytes"] = peak if sys.platform == "darwin" else peak * 1024
    require(not args.receipt.exists(), "independent receipt path must be new")
    args.receipt.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    with args.receipt.open("x") as output:
        json.dump(result, output, sort_keys=True, indent=2)
        output.write("\n")
    print(f"{result['exact_archives']} independently verified {args.phase} archives, {len(result['failures'])} audit failures")
    return bool(result["failures"] or result.get("primary_failures"))


if __name__ == "__main__":
    sys.exit(main())
