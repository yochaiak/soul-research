"""Whole-stream modular differencing and the qualified Sprintz Delta control."""

import ctypes
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import platform
import re
import struct
import subprocess
import tempfile
import zlib

import wire


PAID = Path(__file__).resolve().parent.parent / "soul-compress-002/paid-residual"
SPRINTZ_SCRIPT = PAID / "sprintz/run.py"
SPRINTZ_RECEIPT = PAID / "receipts/sprintz-rosetta-functional.json"
SPRINTZ_SHA256 = "c17d1695b3b544660518b3162b53e1b6a47c606b7191a0a4f77ee033f2875e81"
SPRINTZ_DEPENDENCIES = ("/usr/lib/libc++.1.dylib", "/usr/lib/libSystem.B.dylib")
DLZ1 = b"DLZ1"
U32 = struct.Struct("<I")
MASK = (1 << 32) - 1
MAX_RAW = 4 * 4_096
ZSTD_COMMAND = ("zstd", "-3", "-T1", "--check", "-q", "-c")
TIMEOUT_SECONDS = 30
ERRORS = (OSError, ValueError, RuntimeError, subprocess.SubprocessError)

_sprintz_spec = spec_from_file_location("compress002_sprintz_bridge", SPRINTZ_SCRIPT)
sprintz = module_from_spec(_sprintz_spec)
_sprintz_spec.loader.exec_module(sprintz)


def _raw_bounds(raw):
    wire.require(type(raw) is bytes and len(raw) <= MAX_RAW and len(raw) % U32.size == 0,
                 "expected at most 4096 complete little-endian i32 words")


def _difference(raw, *, inverse=False):
    previous = 0
    result = bytearray()
    for (word,) in U32.iter_unpack(raw):
        if inverse:
            previous = (previous + word) & MASK
            result.extend(U32.pack(previous))
        else:
            result.extend(U32.pack((word - previous) & MASK))
            previous = word
    return bytes(result)


def _crc(raw):
    return U32.pack(zlib.crc32(raw))


def encode_mod32_delta_zstd(raw, scratch=None):
    _raw_bounds(raw)
    version = subprocess.check_output([ZSTD_COMMAND[0], "--version"], text=True, timeout=TIMEOUT_SECONDS)
    wire.require(re.search(r"\bv1\.5\.7\b", version) is not None, "DLZ1 requires Zstandard CLI 1.5.7")
    with tempfile.TemporaryFile(dir=scratch) as source, tempfile.TemporaryFile(dir=scratch) as output:
        source.write(_difference(raw))
        source.seek(0)
        subprocess.run(ZSTD_COMMAND, stdin=source, stdout=output, stderr=subprocess.PIPE,
                       timeout=TIMEOUT_SECONDS, check=True)
        output.seek(0)
        frame = output.read(wire.MAX_ARCHIVE_BYTES + 1)
    wire.require(0 < len(frame) <= wire.MAX_ARCHIVE_BYTES - 8, "DLZ1 frame exceeds archive bound")
    return DLZ1 + frame + _crc(raw)


def decode_mod32_delta_zstd(archive, expected_count=None):
    wire.require(type(archive) is bytes and 13 <= len(archive) <= wire.MAX_ARCHIVE_BYTES
                 and archive[:4] == DLZ1, "invalid DLZ1 archive")
    frame = archive[4:-4]
    backend = wire._backend
    wire.require(frame.startswith(backend.ZSTD_MAGIC) and frame[4] & 7 == 4,
                 "expected a checked regular DLZ1 frame without a dictionary")
    library = backend._zstd()
    extent = backend._checked(library, library.ZSTD_findFrameCompressedSize(frame, len(frame)))
    wire.require(extent == len(frame), "trailing bytes after the DLZ1 frame")
    buffer = ctypes.create_string_buffer(MAX_RAW)
    size = backend._checked(library, library.ZSTD_decompress(buffer, MAX_RAW, frame, len(frame)))
    wire.require(size % U32.size == 0, "incomplete DLZ1 residual word")
    if expected_count is not None:
        wire.require(type(expected_count) is int and 0 <= expected_count <= MAX_RAW // U32.size
                     and size == expected_count * U32.size, "DLZ1 source word count mismatch")
    raw = _difference(buffer.raw[:size], inverse=True)
    wire.require(archive[-4:] == _crc(raw), "DLZ1 source CRC mismatch")
    return raw


def _pinned_binary(binary):
    binary = Path(binary).resolve(strict=True)
    wire.require(binary.stat().st_size <= 8 * 1024 * 1024, "Sprintz bridge file exceeds its extent bound")
    digest = sprintz.sha256(binary.read_bytes())
    wire.require(digest == SPRINTZ_SHA256, f"Sprintz bridge SHA-256 differs: {digest}")
    return binary, digest


def qualify_sprintz(binary):
    if binary is None:
        return {"status": "unavailable", "exact": False, "failure": "Sprintz binary was not supplied"}
    controls = {}
    failures = []
    try:
        binary, digest = _pinned_binary(binary)
        original = json.loads(SPRINTZ_RECEIPT.read_text())
        build = original["build"]
        wire.require(build["binary_sha256"] == digest and build["commit"] == sprintz.SPRINTZ_REV,
                     "published Sprintz build provenance differs")
        linked = subprocess.check_output(["otool", "-L", str(binary)], text=True, timeout=TIMEOUT_SECONDS)
        dependencies = tuple(line.strip().split(maxsplit=1)[0] for line in linked.splitlines()[1:])
        wire.require(dependencies == SPRINTZ_DEPENDENCIES, "Sprintz linked dependencies differ")
        for name, raw in sprintz.controls():
            try:
                measured, _ = sprintz.benchmark(binary, "delta", raw, timed=False)
                wire.require(measured == original["controls"][name]["delta"], "published Sprintz Delta control differs")
                controls[name] = measured
            except TimeoutError:
                raise
            except ERRORS as error:
                controls[name] = {"exact": False, "failure": str(error)}
                failures.append(f"{name}: {error}")
        wire.require(controls.keys() == original["controls"].keys() and len(controls) == 15,
                     "published Sprintz control register differs")
        host = platform.machine()
        receipt = {"binary_sha256": digest, "build": build, "dependencies": list(dependencies),
                   "source_revision": sprintz.SPRINTZ_REV, "codec_architecture": "x86_64",
                   "host_architecture": host, "translated": host == "arm64", "byte_only": True, "controls": controls}
        if failures:
            return {**receipt, "status": "failed", "exact": False, "failure": "; ".join(failures)}
        return {**receipt, "status": "qualified", "exact": True}
    except TimeoutError:
        raise
    except ERRORS as error:
        return {"status": "failed", "exact": False, "failure": str(error), "controls": controls}


def _measured(raw, archive, accounting):
    wire.require(sum(accounting.values()) == len(archive), "baseline ledger differs from complete archive")
    return {"status": "qualified", "exact": True, "input_bytes": len(raw), "input_sha256": sprintz.sha256(raw),
            "archive_sha256": sprintz.sha256(archive), "native_bytes": len(archive) - 8,
            "wire_bytes": len(archive) - 4, "normalized_bytes": len(archive), "accounting": accounting}


def measure(raw, scratch, sprintz_binary):
    """Return exact byte receipts and their complete standalone archives."""
    _raw_bounds(raw)
    receipts, archives = {}, {}
    delta = "mod32_delta_zstd"
    specialist = "sprintz_delta"
    try:
        archive = encode_mod32_delta_zstd(raw, scratch)
        wire.require(decode_mod32_delta_zstd(archive, len(raw) // U32.size) == raw, "DLZ1 exact source mismatch")
        receipts[delta] = _measured(raw, archive, {"tag_bytes": 4, "zstd_frame_bytes": len(archive) - 8,
                                                   "checksum_bytes": 4})
        archives[delta] = archive
    except TimeoutError:
        raise
    except ERRORS as error:
        receipts[delta] = {"status": "failed", "exact": False, "failure": str(error)}
    if sprintz_binary is None:
        receipts[specialist] = {"status": "unavailable", "exact": False, "failure": "Sprintz binary was not supplied"}
        return receipts, archives
    try:
        binary, _ = _pinned_binary(sprintz_binary)
        archive = sprintz.encode_archive(binary, "delta", raw)
        wire.require(sprintz.decode_archive(binary, "delta", archive, len(raw) // U32.size) == raw,
                     "Sprintz Delta exact source mismatch")
        receipts[specialist] = _measured(raw, archive, {"tag_bytes": 4, "native_metadata_bytes": 8,
                                                        "native_payload_bytes": len(archive) - 16, "checksum_bytes": 4})
        archives[specialist] = archive
    except TimeoutError:
        raise
    except ERRORS as error:
        receipts[specialist] = {"status": "failed", "exact": False, "failure": str(error)}
    return receipts, archives
