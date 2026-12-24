#!/usr/bin/env python3
"""Draw held-out tables from the public Socrata catalog without looking at them.

    heldout_select.py catalog OUT.jsonl
    heldout_select.py draw CATALOG.jsonl DATA SOURCES.json

`catalog` saves the metadata of every public table. `draw` leaves out every
table that an earlier study used or read about, every publisher that supplied
a development table and every demonstration site. It orders the rest by a hash,
downloads in that order in the publisher's own export format and keeps the
first that meet the size limits. It prints sizes only.
"""
import hashlib
import json
import re
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLATFORM = HERE.parents[1]
AGENT = {"User-Agent": "soul-research (public table study)"}
CATALOG = "https://api.us.socrata.com/api/catalog/v1?only=dataset&limit=1000&scroll_id="
SEED = "COMPRESS-018/"
EACH = 40  # Tables per cohort.
PER_PUBLISHER = 3
LEAST, MOST = 20_000, 4_000_000  # Bytes of the export.
OPEN = {
    "Public Domain",
    "Public Domain U.S. Government",
    "Creative Commons 1.0 Universal (Public Domain Dedication)",
    "Open Data Commons Public Domain Dedication and License",
    "Creative Commons Attribution 3.0 Unported",
    "Creative Commons Attribution 4.0 International",
    "Creative Commons Attribution | Share Alike 3.0 Unported",
    "Creative Commons Attribution | Share Alike 4.0 International",
    "Open Data Commons Attribution License",
    "Open Data Commons Open Database License",
    "Canada Open Government Licence",
    "Nova Scotia Open Government Licence",
    "New Brunswick Open Government Licence",
}
# Words in the table's name, in the languages of the catalog's publishers.
MONEY = re.compile(
    r"budget|invoice|expend|expens|spending|revenue|financ|payment|fiscal|\btax|\bfund|grant"
    r"|purchas|procure|\bdebt|balance sheet|\bcosts?\b|\bfees?\b|receipts|payable|appropriation"
    r"|presupuest|gasto|ingreso|factur|\bpagos?\b|impuesto|financier|deuda|recaudo|inversi",
    re.IGNORECASE,
)


def get(url, limit=None):
    request = urllib.request.Request(url, headers=AGENT)
    with urllib.request.urlopen(request, timeout=90) as reply:
        if limit is None:
            return reply.read()
        data = reply.read(limit + 1)
        return None if len(data) > limit else data


def catalog(out):
    last, count = "0", 0
    with out.open("w") as file:
        while True:
            for attempt in range(4):
                try:
                    results = json.loads(get(CATALOG + last))["results"]
                    break
                except OSError:
                    time.sleep(5 * (attempt + 1))
            else:
                raise SystemExit("the catalog does not answer")
            if not results:
                break
            for entry in results:
                resource = entry["resource"]
                row = {
                    "id": resource["id"],
                    "publisher": entry["metadata"]["domain"],
                    "license": entry["metadata"].get("license"),
                    "name": resource["name"],
                    "category": entry["classification"].get("domain_category"),
                    "types": Counter(resource.get("columns_datatype") or []),
                    "views": resource.get("page_views", {}).get("page_views_total"),
                    "link": entry.get("permalink"),
                }
                file.write(json.dumps(row) + "\n")
                count += 1
            last = results[-1]["resource"]["id"]
            print(count, flush=True)


def used():
    """Every table that an earlier study scored, reserved or read about."""
    ids = set()
    for path in (PLATFORM / "soul-engine/research").glob("cycle7*/sources.json"):
        ids |= set(re.findall(r"\b[a-z0-9]{4}-[a-z0-9]{4}\b", path.read_text()))
    for path in (PLATFORM / ".scratch/engine/raw").glob("catalog-*.json"):
        ids |= {entry["resource"]["id"] for entry in json.loads(path.read_text())["results"]}
    return ids


def draw(listing, data, out):
    data.mkdir(parents=True, exist_ok=True)
    known = used()
    familiar = {table["publisher"] for table in json.loads((HERE / "development.json").read_text())}
    seen, entries = set(), []
    for row in map(json.loads, listing.open()):
        if (row["id"] not in known and row["id"] not in seen and row["license"] in OPEN
                and row["publisher"] not in familiar and ".demo." not in row["publisher"]):
            seen.add(row["id"])
            entries.append(row)
    entries.sort(key=lambda row: hashlib.sha256((SEED + row["id"]).encode()).hexdigest())
    print(len(known), "used before,", len(entries), "eligible,",
          sum(bool(MONEY.search(row["name"])) for row in entries), "with a financial name")
    kept, tried = [], Counter()
    for cohort in ("financial", "general"):
        publishers = Counter()
        for row in entries:
            if sum(k["cohort"] == cohort for k in kept) == EACH:
                break
            if any(k["id"] == row["id"] for k in kept):
                continue
            if cohort == "financial" and not MONEY.search(row["name"]):
                continue
            if publishers[row["publisher"]] == PER_PUBLISHER:
                continue
            url = f"https://{row['publisher']}/api/v3/views/{row['id']}/export.csv"
            try:
                body = get(url, MOST)
            except Exception as error:  # noqa: BLE001 - every failure is counted
                tried[cohort, type(error).__name__] += 1
                continue
            if body is None or len(body) < LEAST:
                tried[cohort, "too large" if body is None else "too small"] += 1
                continue
            sha = hashlib.sha256(body).hexdigest()
            if any(k["sha256"] == sha for k in kept):
                tried[cohort, "same content"] += 1
                continue
            tried[cohort, "kept"] += 1
            publishers[row["publisher"]] += 1
            (data / f"{row['id']}.csv").write_bytes(body)
            kept.append({
                "id": row["id"], "file": f"{row['id']}.csv", "cohort": cohort,
                "publisher": row["publisher"], "title": row["name"], "category": row["category"],
                "license": row["license"], "page": row["link"], "url": url,
                "retrieved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "bytes": len(body), "sha256": sha,
            })
            print(cohort, len([k for k in kept if k["cohort"] == cohort]), row["id"], len(body), flush=True)
            out.write_text(json.dumps(kept, indent=1, ensure_ascii=False) + "\n")
    print({" ".join(key): count for key, count in tried.items()})


if __name__ == "__main__":
    if sys.argv[1] == "catalog":
        catalog(Path(sys.argv[2]))
    else:
        draw(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
