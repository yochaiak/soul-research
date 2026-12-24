#!/usr/bin/env python3
"""Print the tables of REPORT.md from the receipts of a run.

    tables.py SOURCES.json TOTALS.json[.gz] [totals|finders|files|time]
"""
import gzip
import json
import sys
from pathlib import Path

GROUPS = ("financial", "general")
CODECS = {"cm": "SOUL Compress cm", "xz": "xz -9e", "zstd": "zstd -22 --long"}
FINDERS = {
    "engine": "Engine",
    "simple": "Simple search",
    "ransac": "RANSAC",
    "simple+ransac": "Simple + RANSAC",
    "simple+engine": "Simple + Engine",
    "all": "Simple + RANSAC + Engine",
    "conventional": "Simple + RANSAC + long sums",
    "engine-for-ransac": "Simple + Engine + long sums",
    "everything": "All four",
}


def percent(new, old):
    return f"{100 * (new / old - 1):+.1f}%".replace("-", "−")


def read(path):
    data = Path(path).read_bytes()
    return json.loads(gzip.decompress(data) if path.endswith(".gz") else data)


def line(*cells):
    print("| " + " | ".join(str(cell) for cell in cells) + " |")


def both(result, codec, key):
    return sum(result["groups"][f"{codec}, {group}"]["totals"][key] for group in GROUPS)


def totals(result):
    line("Archive", "Group", "Ordinary", "Without rules", "With rules", "Change", "Engine's own")
    line("---", "---", "---:", "---:", "---:", "---:", "---:")
    for codec, name in CODECS.items():
        for group in (*GROUPS, "both"):
            def total(key):
                if group == "both":
                    return both(result, codec, key)
                return result["groups"][f"{codec}, {group}"]["totals"][key]

            free, best = total("better of both, no rules"), total("rules of everything")
            own = total("rules of simple+ransac") - total("rules of all")
            line(name, group.capitalize(), f"{total('plain'):,}", f"{free:,}", f"{best:,}",
                 f"**{percent(best, free)}**", f"{own:,}".replace("-", "−"))


def finders(result):
    line("Rules found by", *(group.capitalize() for group in GROUPS), "Both", "Change")
    line("---", "---:", "---:", "---:", "---:")
    free = both(result, "cm", "better of both, no rules")
    for key, name in {"better of both, no rules": "Nobody (without rules)", **{f"rules of {k}": v for k, v in FINDERS.items()}}.items():
        value = both(result, "cm", key)
        cells = [f"{result['groups'][f'cm, {group}']['totals'][key]:,}" for group in GROUPS]
        line(name, *cells, f"{value:,}", "" if value == free else percent(value, free))


def archive(entry, arm="everything"):
    sizes = entry["sizes"]["cm"]
    free = min(sizes["plain"], sizes.get("col-none", sizes["plain"]))
    best = free
    if "refused" not in entry and entry["arms"][arm]["rules"]:
        best = min(free, sizes[f"col-{arm}"], sizes[f"row-{arm}"])
    return sizes["plain"], free, best


def files(sources, result):
    line("Table", "Publisher", "Original", "Ordinary", "Without rules", "With rules", "Change", "Rules")
    line("---", "---", "---:", "---:", "---:", "---:", "---:", "---:")
    about = {source["id"]: source for source in sources}
    for group in GROUPS:
        entries = [entry for entry in result["files"] if entry["cohort"] == group]
        entries.sort(key=lambda entry: archive(entry)[2] / archive(entry)[1])
        for entry in entries:
            source = about[entry["id"]]
            plain, free, best = archive(entry)
            title = source["title"].replace("|", "/").strip()
            title = title if len(title) <= 60 else title[:57].rstrip() + "…"
            rules = "refused" if "refused" in entry else len(entry["arms"]["everything"]["rules"])
            line(f"[{title}]({source['page']})", source["publisher"], f"{entry['bytes']:,}", f"{plain:,}", f"{free:,}",
                 f"{best:,}", percent(best, free) if best != free else "0", rules)
        print()


def seconds(result):
    entries = [entry for entry in result["files"] if "refused" not in entry]
    print("parse", round(sum(e["seconds"]["parse"] for e in entries), 1), "cost", round(sum(e["seconds"]["cost"] for e in entries), 1))
    for arm in FINDERS:
        found = sorted(entry["arms"][arm]["find"] for entry in entries)
        chose = sum(entry["arms"][arm]["choose"] for entry in entries)
        print(arm, "find", round(sum(found), 1), "median", round(found[len(found) // 2], 2), "largest", round(found[-1], 1), "choose", round(chose, 1))


def main():
    sources, result = read(sys.argv[1]), read(sys.argv[2])
    for name in sys.argv[3:] or ("totals", "finders", "files", "time"):
        {"totals": lambda: totals(result), "finders": lambda: finders(result),
         "files": lambda: files(sources, result), "time": lambda: seconds(result)}[name]()
        print()


if __name__ == "__main__":
    main()
