"""Pinned standalone conventional payloads for COMPRESS-013 external data."""

from dataclasses import dataclass
import os
import re
import selectors
import signal
import subprocess
import sys
import tempfile
from time import monotonic, perf_counter_ns
from typing import NamedTuple


MAX_SOURCE_BYTES = 32_768
MAX_PAYLOAD_BYTES = 65_536 - 14
MAX_RSS_BYTES = 1024**3
TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class Codec:
    program: str
    options: tuple[str, ...]
    restore: tuple[str, ...]


class Run(NamedTuple):
    """Exact native bytes, subprocess wall time and codec-child peak RSS."""

    data: bytes
    elapsed_ns: int
    peak_rss_bytes: int


XZ = ("--threads=1", "--memlimit-compress=1GiB", "--memlimit-decompress=1GiB", "-q", "-c")
ZSTD = ("-T1", "-M1024", "--check", "-q", "-c")
ZSTD_DECODE = ("-d", "-M1024", "--check", "-q", "-c")
CODECS = {
    "raw": None,
    "zstd_3": Codec("zstd", ("-3", *ZSTD), ZSTD_DECODE),
    "zstd_19": Codec("zstd", ("-19", *ZSTD), ZSTD_DECODE),
    "brotli_5": Codec("brotli", ("-q", "5", "-c"), ("-d", "-c")),
    "brotli_11": Codec("brotli", ("-q", "11", "-c"), ("-d", "-c")),
    "xz_6": Codec("xz", ("--format=xz", "--check=crc64", "-6", *XZ), ("--format=xz", "-d", *XZ)),
    "xz_9e": Codec("xz", ("--format=xz", "--check=crc64", "-9e", *XZ), ("--format=xz", "-d", *XZ)),
    "xz_delta16_6": Codec("xz", ("--format=xz", "--check=crc64", "--delta=dist=16", "--lzma2=preset=6", *XZ),
                         ("--format=xz", "-d", *XZ)),
    "lzma_9e": Codec("xz", ("--format=lzma", "-9e", *XZ), ("--format=lzma", "-d", *XZ)),
    "bzip2_9": Codec("bzip2", ("-9", "-z", "-c"), ("-d", "-c")),
}
VERSIONS = {
    "zstd": ("--version", r"\bv(1\.5\.7)\b"),
    "brotli": ("--version", r"^brotli (1\.1\.0)\s*$"),
    "xz": ("--version", r"\bXZ Utils\) (5\.8\.4)\b"),
    "bzip2": ("--help", r"\bVersion (1\.0\.8)\b"),
}


def _environment():
    return {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C"}


def check_versions():
    """Reject executable-version substitutions before scoring."""
    versions = {}
    for program, (option, pattern) in VERSIONS.items():
        result = subprocess.run((program, option), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=5, env=_environment(), check=True)
        match = re.search(pattern.encode(), result.stdout)
        if match is None:
            raise ValueError(f"{program} does not match the frozen version")
        versions[program] = match.group(1).decode("ascii")
        if program == "xz" and b"liblzma 5.8.4" not in result.stdout:
            raise ValueError("xz does not report the frozen liblzma version")
    return versions


def _timing():
    if sys.platform == "darwin":
        return "-l", rb"(?m)^\s*(\d+)\s+maximum resident set size\s*$", 1
    if sys.platform.startswith("linux"):
        return "-v", rb"(?m)^\s*Maximum resident set size \(kbytes\):\s*(\d+)\s*$", 1024
    raise RuntimeError("codec RSS measurement requires macOS or GNU time on Linux")


def _read_bounded(process, limit, deadline):
    data = bytearray()
    with selectors.DefaultSelector() as available:
        available.register(process.stdout, selectors.EVENT_READ)
        while True:
            remaining = deadline - monotonic()
            if remaining <= 0 or not available.select(remaining):
                raise TimeoutError("conventional codec exceeded the 30-second wall cap")
            block = os.read(process.stdout.fileno(), min(65_536, limit - len(data) + 1))
            if not block:
                return bytes(data)
            data.extend(block)
            if len(data) > limit:
                raise ValueError("conventional codec exceeded the registered output extent")


def _run(command, data, output_limit):
    option, pattern, units = _timing()
    with tempfile.TemporaryFile() as source, tempfile.TemporaryFile() as diagnostic:
        source.write(data)
        source.seek(0)
        started = perf_counter_ns()
        deadline = monotonic() + TIMEOUT_SECONDS
        with subprocess.Popen(("/usr/bin/time", option, *command), stdin=source, stdout=subprocess.PIPE,
                              stderr=diagnostic, env=_environment(), start_new_session=True) as process:
            try:
                output = _read_bounded(process, output_limit, deadline)
                ret = process.wait(timeout=max(0, deadline - monotonic()))
            except BaseException:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                raise
        elapsed = perf_counter_ns() - started
        diagnostic.seek(0)
        log = diagnostic.read(64 * 1024)
    if ret != 0:
        raise ValueError(f"{command[0]} exit {ret}: {log[:512].decode('utf-8', errors='replace').strip()}")
    rss = re.search(pattern, log)
    if rss is None or not 0 < int(rss.group(1)) * units <= MAX_RSS_BYTES:
        raise ValueError(f"{command[0]} had unverified RSS or exceeded the 1 GiB cap")
    return Run(output, elapsed, int(rss.group(1)) * units)


def encode(arm, source):
    """Encode source bytes without file names, external dictionaries or side data."""
    if not isinstance(source, bytes) or len(source) > MAX_SOURCE_BYTES:
        raise ValueError("invalid external source size")
    codec = CODECS[arm]
    if codec is None:
        return Run(source, 0, 0)
    options = codec.options
    if codec.program == "zstd":
        options = (*options, f"--stream-size={len(source)}")
    return _run((codec.program, *options), source, MAX_PAYLOAD_BYTES)


def decode(arm, archive, *, expected_bytes):
    """Restore one native payload with an exact output limit from the caller."""
    if type(expected_bytes) is not int or not 0 <= expected_bytes <= MAX_SOURCE_BYTES:
        raise ValueError("invalid external restore extent")
    if not isinstance(archive, bytes) or len(archive) > MAX_PAYLOAD_BYTES:
        raise ValueError("invalid external payload size")
    codec = CODECS[arm]
    output = (Run(archive, 0, 0) if codec is None else
              _run((codec.program, *codec.restore), archive, expected_bytes))
    if len(output.data) != expected_bytes:
        raise ValueError("conventional codec restored the wrong output extent")
    return output
