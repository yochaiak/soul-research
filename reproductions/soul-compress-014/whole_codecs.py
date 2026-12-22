"""Pinned exact native codecs for the whole-file MLR1 study."""

from dataclasses import replace
import importlib.util
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib

from layout_wire import ARCHIVE_CAP, HEADER, SOURCE_CAP


BACKEND = Path(__file__).resolve().parents[1] / "soul-compress-013" / "external_codecs.py"
SPEC = importlib.util.spec_from_file_location("compress014_frozen_codec_receiver", BACKEND)
_prior = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = _prior
SPEC.loader.exec_module(_prior)

Run = _prior.Run
CODEC_IDS = {name: tag for tag, name in enumerate((
    "raw", "zstd_3", "zstd_19", "brotli_5", "brotli_11", "xz_6", "xz_9e",
    "lzma_9e", "bzip2_9", "xz_delta16_6", "xz_delta3_6", "pnm_png_9",
))}
NAMES = {tag: name for name, tag in CODEC_IDS.items()}
_CODECS = dict(_prior.CODECS)
for name in ("zstd_3", "zstd_19"):
    codec = _CODECS[name]
    _CODECS[name] = replace(codec, options=tuple("-M1MiB" if flag == "-M1024" else flag for flag in codec.options),
                            restore=tuple("-M1MiB" if flag == "-M1024" else flag for flag in codec.restore))
_CODECS["xz_delta3_6"] = replace(
    _CODECS["xz_delta16_6"], options=tuple(
        "--delta=dist=3" if flag == "--delta=dist=16" else flag
        for flag in _CODECS["xz_delta16_6"].options
    ),
)

MAX_PAYLOAD = ARCHIVE_CAP - HEADER.size
_PNM_CAP = 4096
_PNM_SEPARATORS = b" \t\r\n\v\f"
_PNM_LENGTH = struct.Struct("<H")
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PNG_HEADER = struct.Struct(">IIBBBBB")
_PNG_PREFIX = struct.Struct(">I4s")
_FFMPEG = ("ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-xerror")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def check_versions():
    versions = _prior.check_versions()
    result = subprocess.run(("ffmpeg", "-version"), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=5, env=_prior._environment(), check=True)
    _require(re.match(rb"ffmpeg version 8\.1\.1\b", result.stdout), "ffmpeg does not match the frozen version")
    versions["ffmpeg"] = "8.1.1"
    return versions


def _pnm_shape(data, extent):
    raw = data[:_PNM_CAP]
    _require(len(raw) > 3 and raw[:2] in (b"P5", b"P6") and raw[2] in _PNM_SEPARATORS,
             "invalid P5/P6 identifier")
    cursor = 2
    fields = []
    for _ in range(3):
        while cursor < len(raw):
            if raw[cursor] in _PNM_SEPARATORS:
                cursor += 1
            elif raw[cursor] == 35:
                line_end = re.search(rb"[\r\n]", raw[cursor:])
                _require(line_end is not None, "unfinished PNM comment")
                cursor += line_end.end()
            else:
                break
        token = re.match(rb"[0-9]{1,10}(?=[ \t\r\n\v\f#])", raw[cursor:])
        _require(token is not None, "invalid PNM numeric field")
        fields.append(int(token[0]))
        cursor += token.end()
    width, height, maximum = fields
    channels = 1 if raw[:2] == b"P5" else 3
    pixels = width * height * channels
    _require(width > 0 and height > 0 and maximum == 255 and pixels <= SOURCE_CAP,
             "PNM requires a bounded 8-bit raster with maximum 255")
    _require(cursor < len(raw) and raw[cursor] in _PNM_SEPARATORS, "PNM header has no raster separator")
    separator = cursor
    cursor += 1
    if raw[separator:cursor + 1] == b"\r\n" and extent - cursor == pixels + 1:
        cursor += 1
    _require(extent == cursor + pixels, "PNM raster extent differs from its header")
    return width, height, channels, cursor


def _check_native_png(png, width, height, channels):
    _require(png.startswith(_PNG_SIGNATURE), "invalid native PNG signature")
    offset = len(_PNG_SIGNATURE)
    first = True
    while offset + 12 <= len(png):
        size, kind = _PNG_PREFIX.unpack_from(png, offset)
        payload_end = offset + 8 + size
        next_chunk = payload_end + 4
        _require(next_chunk <= len(png), "truncated native PNG chunk")
        _require(int.from_bytes(png[payload_end:next_chunk], "big") == zlib.crc32(png[offset + 4:payload_end]),
                 "incorrect native PNG chunk CRC")
        if first:
            expected = (width, height, 8, 0 if channels == 1 else 2, 0, 0, 0)
            _require(kind == b"IHDR" and size == _PNG_HEADER.size and _PNG_HEADER.unpack_from(png, offset + 8) == expected,
                     "incorrect native PNG dimensions or raster format")
            first = False
        if kind == b"IEND":
            _require(size == 0 and next_chunk == len(png), "trailing bytes after native PNG")
            return
        offset = next_chunk
    raise ValueError("native PNG lacks IEND")


def _encode_pnm(source):
    width, height, channels, extent = _pnm_shape(source, len(source))
    fmt = "gray" if channels == 1 else "rgb24"
    output = _prior._run(
        (*_FFMPEG, "-f", "rawvideo", "-pixel_format", fmt, "-video_size", f"{width}x{height}",
         "-framerate", "1", "-threads", "1", "-i", "pipe:0", "-frames:v", "1", "-threads", "1",
         "-c:v", "png", "-compression_level", "9", "-pred", "mixed", "-f", "image2pipe", "pipe:1"),
        source[extent:], MAX_PAYLOAD - _PNM_LENGTH.size - extent,
    )
    _check_native_png(output.data, width, height, channels)
    return Run(_PNM_LENGTH.pack(extent) + source[:extent] + output.data, output.elapsed_ns, output.peak_rss_bytes)


def _decode_pnm(payload, expected_bytes):
    _require(len(payload) > _PNM_LENGTH.size, "missing PNM header extent")
    length, = _PNM_LENGTH.unpack_from(payload)
    start = _PNM_LENGTH.size
    _require(0 < length <= _PNM_CAP and start + length < len(payload), "invalid stored PNM header extent")
    header, png = payload[start:start + length], payload[start + length:]
    width, height, channels, extent = _pnm_shape(header, expected_bytes)
    _require(extent == length, "extra bytes in the stored PNM header")
    _check_native_png(png, width, height, channels)
    fmt = "gray" if channels == 1 else "rgb24"
    output = _prior._run(
        (*_FFMPEG, "-threads", "1", "-f", "image2pipe", "-c:v", "png", "-i", "pipe:0",
         "-frames:v", "1", "-threads", "1", "-f", "rawvideo", "-pix_fmt", fmt, "pipe:1"),
        png, expected_bytes - extent,
    )
    return Run(header + output.data, output.elapsed_ns, output.peak_rss_bytes)


def encode(arm, source):
    _require(isinstance(source, bytes) and 1 <= len(source) <= SOURCE_CAP, "invalid whole-file source size")
    if arm == "pnm_png_9":
        return _encode_pnm(source)
    codec = _CODECS[arm]
    if codec is None:
        return Run(source, 0, 0)
    options = codec.options
    if codec.program == "zstd":
        options = (*options, f"--stream-size={len(source)}")
    return _prior._run((codec.program, *options), source, MAX_PAYLOAD)


def decode(arm, payload, *, expected_bytes):
    _require(type(expected_bytes) is int and 1 <= expected_bytes <= SOURCE_CAP, "invalid whole-file restore extent")
    _require(isinstance(payload, bytes) and 1 <= len(payload) <= MAX_PAYLOAD, "invalid whole-file native payload extent")
    if arm == "pnm_png_9":
        output = _decode_pnm(payload, expected_bytes)
    else:
        codec = _CODECS[arm]
        output = (Run(payload, 0, 0) if codec is None else
                  _prior._run((codec.program, *codec.restore), payload, expected_bytes))
    _require(len(output.data) == expected_bytes, "whole-file codec restored the wrong output extent")
    return output
