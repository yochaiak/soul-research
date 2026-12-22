#!/usr/bin/env python3
"""Run the frozen COMPRESS-001 receipt from a Git checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
RESEARCH_REV = "53743fb5a7dbac90f4e60d02dffc9252006cdcae"
ENGINE_REV = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
SOURCE = "tools/replay_wasm.mjs"

BASELINES = {
    "gzip": (("-n", "-6", "-c"), ("-d", "-c"), ("--version",)),
    "xz": (("-6", "-T1", "-c"), ("-d", "-c"), ("--version",)),
    "zstd": (("-3", "-T1", "-q", "-c"), ("-d", "-q", "-c"), ("--version",)),
    "brotli": (("-q", "5", "-c"), ("-d", "-c"), ("--version",)),
    "lz4": (("-3", "-q", "-c"), ("-d", "-q", "-c"), ("--version",)),
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def command(*args, data=None):
    return subprocess.run(args, input=data, stdout=subprocess.PIPE, check=True, cwd=HERE).stdout


def timed(args, data):
    first = command(*args, data=data)
    start = perf_counter()
    result = command(*args, data=data)
    elapsed = perf_counter() - start
    if result != first:
        raise ValueError(f"second call returned different bytes: {args[0]}")
    return result, elapsed


def measured_method(encode, decode, original):
    archive, encode_seconds = timed(encode, original)
    restored, decode_seconds = timed(decode, archive)
    if restored != original:
        raise ValueError(f"incorrect reconstruction by {decode[0]}")
    return archive, {
        "archive_bytes": len(archive),
        "archive_sha256": sha256(archive),
        "encode_seconds": round(encode_seconds, 6),
        "decode_seconds": round(decode_seconds, 6),
        "encode_MB_s": round(len(original) / encode_seconds / 1e6, 3),
        "decode_MB_s": round(len(original) / decode_seconds / 1e6, 3),
        "byte_exact": True,
    }


def source_from_history():
    return command("git", "show", f"{RESEARCH_REV}:{SOURCE}")


def system():
    result = {"platform": platform.system(), "release": platform.release(), "machine": platform.machine()}
    if result["platform"] == "Darwin":
        result["cpu"] = command("sysctl", "-n", "machdep.cpu.brand_string").decode().strip()
    return result


def run(directory):
    frozen = (HERE / "protocol.sha256").read_text().split()[0]
    if sha256((HERE / "PROTOCOL.md").read_bytes()) != frozen:
        raise ValueError("frozen protocol digest mismatch")
    directory.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cargo", "build", "--release", "--locked"], check=True, cwd=HERE)
    executable = HERE / "target" / "release" / ("compress-001.exe" if platform.system() == "Windows" else "compress-001")
    counts = json.loads(command(executable, "census"))
    expected_counts = {"by_depth": [1 << depth for depth in range(1, 17)], "across_depths": 131070}
    if counts != expected_counts:
        raise ValueError(f"Scope uniqueness hypothesis falsified: {counts}")
    command(executable, "fixtures", directory)
    (directory / "public-source.bin").write_bytes(source_from_history())
    independent = json.loads(command(sys.executable, "-B", "independent-verifier.py", "--engine", executable))
    (directory / "independent.json").write_text(json.dumps(independent, indent=2) + "\n")

    versions = {}
    unavailable = []
    for method, (_, _, version) in BASELINES.items():
        if shutil.which(method):
            version_output = subprocess.check_output((method, *version), stderr=subprocess.STDOUT)
            versions[method] = version_output.decode().splitlines()[0]
        else:
            unavailable.append(method)
    results = {}
    filenames = ("ordered", "sampled", "out-of-law", "pseudorandom", "public-source")
    for name in filenames:
        original = (directory / f"{name}.bin").read_bytes()
        archive, engine = measured_method((executable, "encode"), (executable, "decode"), original)
        (directory / f"{name}.sca").write_bytes(archive)
        if name in {"ordered", "sampled"}:
            expected_size = 9 + 2 * (len(original) // 256)
            if archive[4] != 16 or archive[:4] != b"SCA1" or len(archive) != expected_size:
                raise ValueError(f"unexpected explicit-mode archive for {name}")
        elif archive[4] != 0 or archive[9:] != original:
            raise ValueError(f"no literal fallback for {name}")

        methods = {"raw": {"archive_bytes": len(original), "byte_exact": True}}
        methods["engine"] = engine
        if name in {"ordered", "sampled"}:
            comparator = independent["engine_cross_check"][name]
            if not comparator["restored_exactly_by_both_readers"]:
                raise ValueError(f"independent exact reader failed for {name}")
            methods["explicit_commands_conventional_reader"] = {
                "archive_bytes": comparator["complete_archive_bytes"],
                "byte_exact": True,
            }
        for method, (encode, decode, _) in BASELINES.items():
            if method in versions:
                _, methods[method] = measured_method((method, *encode), (method, *decode), original)
        if name == "ordered":
            expected_payload = b"".join(word.to_bytes(2, "big") for word in range(65536))
            if archive[9:] != expected_payload:
                raise ValueError("ordered archive command payload differs")
            implicit = b"SCA1\xff" + (65536).to_bytes(4, "little")
            restored, elapsed = timed((executable, "decode"), implicit)
            if restored != original:
                raise ValueError("implicit enumeration reconstruction differs")
            methods["implicit_enumeration"] = {
                "archive_bytes": len(implicit),
                "byte_exact": True,
                "decode_seconds": round(elapsed, 6),
                "decode_MB_s": round(len(original) / elapsed / 1e6, 3),
            }
        comparators = {method: data for method, data in methods.items() if method != "engine"}
        best = min(comparators, key=lambda method: comparators[method]["archive_bytes"])
        engine_bytes = engine["archive_bytes"]
        best_bytes = comparators[best]["archive_bytes"]
        results[name] = {
            "original_bytes": len(original),
            "original_sha256": sha256(original),
            "engine_mode": archive[4],
            "engine_savings": round(1 - engine_bytes / len(original), 9),
            "best_measured_comparator": best,
            "engine_advantage": round(1 - engine_bytes / best_bytes, 9),
            "methods": methods,
        }

    return {
        "protocol_sha256": frozen,
        "engine_rev": ENGINE_REV,
        "research_source_fixture": f"{RESEARCH_REV}:{SOURCE}",
        "census": counts,
        "environment": system(),
        "rustc": command("rustc", "--version").decode().strip(),
        "baseline_versions": versions,
        "unavailable_baselines": unavailable,
        "timing_scope": "Single warmed subprocess measurement. Includes pipe I/O and startup.",
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path, help="temporary output directory for generated fixtures and archives")
    args = parser.parse_args()
    print(json.dumps(run(args.directory.resolve()), indent=2))


if __name__ == "__main__":
    main()
