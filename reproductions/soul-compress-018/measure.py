#!/usr/bin/env python3
"""Archive files with SOUL Compress cm, xz -9e and zstd -22 --long.

    measure.py LIST OUT.jsonl [workers] [codec,codec] [restore]

LIST has one "key<TAB>path" per line. Results are appended and keyed by the
SHA-256 of the input, so equal payloads of different variants are archived
once and an interrupted run continues. With `restore`, every archive is also
decompressed and compared with its input.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOUL = HERE / "target-sc/release/soul-compress"
CODECS = {
    "cm": lambda source, target: [SOUL, "compress", source, "-o", target, "--method", "cm"],
    "xz": lambda source, target: ["sh", "-c", 'xz -9e -T1 -k -c "$1" > "$2"', "sh", source, target],
    "zstd": lambda source, target: ["zstd", "-q", "--ultra", "-22", "--long=27", "--single-thread", source, "-o", target],
}
BACK = {
    "cm": lambda archive, target: [SOUL, "decompress", archive, "-o", target],
    "xz": lambda archive, target: ["sh", "-c", 'xz -d -k -c "$1" > "$2"', "sh", archive, target],
    "zstd": lambda archive, target: ["zstd", "-q", "-d", "--long=27", archive, "-o", target],
}
lock = threading.Lock()


def digest(path):
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def main():
    listing, out = Path(sys.argv[1]), Path(sys.argv[2])
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    codecs = sys.argv[4].split(",") if len(sys.argv) > 4 else list(CODECS)
    restore = "restore" in sys.argv[5:]
    done = set()
    if out.exists():
        done = {(row["sha256"], row["codec"]) for row in map(json.loads, out.open())}
    jobs = []
    for line in listing.read_text().splitlines():
        key, path = line.split("\t")
        sha = digest(path)
        for codec in codecs:
            if (sha, codec) not in done:
                done.add((sha, codec))
                jobs.append((os.path.getsize(path) * (4 if codec == "cm" else 1), key, path, sha, codec))
    jobs.sort()
    print(len(jobs), "archives to make", flush=True)

    def run(job):
        _, key, path, sha, codec = job
        with tempfile.TemporaryDirectory(dir=HERE / "runs") as folder:
            target = Path(folder) / "archive"
            start = time.monotonic()
            done = subprocess.run(
                [str(part) for part in CODECS[codec](path, target)], capture_output=True, text=True
            )
            seconds = time.monotonic() - start
            if done.returncode:
                raise RuntimeError(f"{key} {codec}: {done.stderr}")
            back = None
            if restore:
                start = time.monotonic()
                again = Path(folder) / "restored"
                subprocess.run([str(part) for part in BACK[codec](target, again)], check=True)
                back = round(time.monotonic() - start, 3)
                if digest(again) != sha:
                    raise RuntimeError(f"{key} {codec}: the restored file differs")
            row = {
                "key": key, "codec": codec, "sha256": sha, "input": os.path.getsize(path),
                "bytes": target.stat().st_size, "seconds": round(seconds, 3),
                **({"restored": True, "restore_seconds": back} if restore else {}),
            }
        with lock, out.open("a") as file:
            file.write(json.dumps(row) + "\n")

    with ThreadPoolExecutor(workers) as pool:
        for job in [pool.submit(run, job) for job in jobs]:
            job.result()


if __name__ == "__main__":
    main()
