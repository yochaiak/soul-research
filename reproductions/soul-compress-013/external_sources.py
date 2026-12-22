"""Acquire only the preregistered real objects and materialize exact evaluation views."""

import csv
from datetime import datetime, timedelta
from hashlib import sha1, sha256
from io import TextIOWrapper
import json
from pathlib import Path
import re
import struct
import subprocess
from urllib.parse import urlparse
from urllib.request import urlopen
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
SOURCE_CAP = 64 * 1024**2
ROWS = 2048
PREFIX = 512
POINT = struct.Struct("<4i")
BEIJING = "PRSA_Data_Aotizhongxin_20130301-20170228.csv"
FIELD_NAMES = ("PM2.5", "PM10", "SO2", "NO2")
I32_MIN = -(1 << 31)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def source_plan():
    return json.loads((HERE / "external-sources.json").read_bytes())


def _transport(spec, path):
    if "url" in spec:
        request = urlopen(spec["url"], timeout=30)
        if urlparse(request.url).scheme != "https":
            request.close()
            raise ValueError("upstream transport must remain HTTPS")
    else:
        require(subprocess.check_output(["sw_vers", "-buildVersion"], text=True).strip() == spec["build"],
                "the registered macOS build differs")
        request = Path(spec["local"]).open("rb")
    hasher = sha256()
    extent = 0
    with request as incoming, path.open("xb") as output:
        while chunk := incoming.read(1024**2):
            extent += len(chunk)
            require(extent <= SOURCE_CAP, "registered source transport exceeds 64 MiB")
            hasher.update(chunk)
            output.write(chunk)
    digest = hasher.hexdigest()
    require(extent > 0 and extent == spec.get("transport_bytes", extent), "upstream source length differs")
    require(digest == spec.get("transport_sha256", digest), "upstream source digest differs")
    if "git_blob" in spec:
        oid = sha1(f"blob {extent}\0".encode("ascii"), usedforsecurity=False)
        with path.open("rb") as file:
            while chunk := file.read(1024**2):
                oid.update(chunk)
        require(oid.hexdigest() == spec["git_blob"], "upstream Git blob identity differs")
    return extent, digest


def _integer(value):
    if value == "NA":
        return I32_MIN
    require(re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", value) is not None, "unexpected measurement token")
    whole, _, fraction = value.lstrip("+-").partition(".")
    digits = fraction.rstrip("0")
    require(len(digits) <= 4, "measurement is finer than one ten-thousandth")
    exact = int(whole) * 10_000 + int(digits.ljust(4, "0"))
    if value.startswith("-"):
        exact = -exact
    require(I32_MIN < exact < 1 << 31, "measurement leaves signed exact ten-thousandths range")
    return exact


def beijing_rows(path):
    with ZipFile(path) as package:
        members = [entry for entry in package.infolist() if entry.filename.rsplit("/", 1)[-1] == BEIJING]
        require(len(members) == 1 and members[0].file_size <= 8 * 1024**2, "unexpected UCI station file")
        with TextIOWrapper(package.open(members[0]), encoding="ascii", newline="") as stream:
            reader = csv.DictReader(stream)
            require(set(("No", "year", "month", "day", "hour", "station", *FIELD_NAMES)) <= set(reader.fieldnames or ()),
                    "registered Beijing fields missing")
            base = datetime(2013, 3, 1)
            for index in range(ROWS):
                row = next(reader, None)
                require(row is not None and int(row["No"]) == index + 1 and row["station"] == "Aotizhongxin",
                        "registered station row is missing or out of order")
                timestamp = datetime(*(int(row[value]) for value in ("year", "month", "day", "hour")))
                require(timestamp == base + timedelta(hours=index), "unexpected Beijing chronology")
                yield tuple(_integer(row[field]) for field in FIELD_NAMES)


def acquire(spec, path):
    extent, transport_digest = _transport(spec, path)
    if spec["kind"] == "beijing":
        blob = b"".join(POINT.pack(*row) for row in beijing_rows(path))
    else:
        require(spec["kind"] == "slice" and spec["view"] == 0, "unexpected source admission rule")
        with path.open("rb") as file:
            file.seek(spec["offset"])
            blob = file.read(4 * ROWS)
    require(len(blob) == ROWS * (4 if spec["view"] == 0 else POINT.size), "source domain extent differs")
    return blob, {"transport_bytes": extent, "transport_sha256": transport_digest,
                  "source_sha256": sha256(blob).hexdigest(), "source_bytes": len(blob), "view": spec["view"]}
