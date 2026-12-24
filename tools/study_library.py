"""Render the study library page from the public study catalog. Standard library only.

    python3 -B tools/study_library.py            write library.html
    python3 -B tools/study_library.py --check    fail if library.html or the catalog is out of date
"""
import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from string import Template
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog/reproductions.json"
TEMPLATE = Path(__file__).with_name("study_library.template.html")
PAGE = ROOT / "library.html"
FOLDERS = ("reproductions", "research", "studies")
REPOSITORY = "https://github.com/yochaiak/soul-research"


def packages(root=ROOT):
    """Every study package on this branch, as a repository path."""
    return sorted(p.relative_to(root).as_posix() for folder in FOLDERS
                  for p in (root / folder).iterdir() if p.is_dir() and not p.name.startswith((".", "__")))


def text(value, limit):
    if not isinstance(value, str) or value != " ".join(value.split()) or not 0 < len(value) <= limit:
        raise ValueError(f"Text is empty, too long or badly spaced: {value!r}")
    return escape(value)


def only(record, required, optional=()):
    if not isinstance(record, dict) or set(required) - set(record) or set(record) - set(required) - set(optional):
        raise ValueError(f"Unexpected or missing fields: {sorted(record)}")
    return record


def load(path=CATALOG, root=ROOT):
    data = only(json.loads(path.read_text(encoding="utf-8")), ("schema", "about", "commit", "groups"))
    if data["schema"] != 1 or not re.fullmatch(r"[0-9a-f]{40}", data["commit"]):
        raise ValueError("Unknown schema or commit")
    listed, anchors = [], set()
    for group in data["groups"]:
        only(group, ("id", "title", "intro", "studies"), ("story",))
        if not re.fullmatch(r"[a-z][a-z0-9-]*", group["id"]) or group["id"] in anchors:
            raise ValueError(f"Bad or repeated group: {group['id']}")
        anchors.add(group["id"])
        if "story" in group:
            only(group["story"], ("page", "label"))
            if not (root / group["story"]["page"]).is_file():
                raise ValueError(f"No such page: {group['story']['page']}")
        for study in group["studies"]:
            only(study, ("path", "report", "title", "result", "date"), ("pull",))
            if not (root / study["path"] / study["report"]).is_file():
                raise ValueError(f"No such report: {study['path']}/{study['report']}")
            if date.fromisoformat(study["date"]).isoformat() != study["date"]:
                raise ValueError(f"Bad date: {study['path']}")
            if "pull" in study and (type(study["pull"]) is not int or study["pull"] < 1):
                raise ValueError(f"Bad pull request number: {study['path']}")
            listed.append(study["path"])
    if len(set(listed)) != len(listed):
        raise ValueError("A study is listed twice")
    found = set(packages(root))
    if found - set(listed):
        raise ValueError("Missing from catalog/reproductions.json: " + ", ".join(sorted(found - set(listed))))
    if set(listed) - found:
        raise ValueError("No such study: " + ", ".join(sorted(set(listed) - found)))
    return data


def day(value):
    d = date.fromisoformat(value)
    return f'<time datetime="{value}">{d.day} {d:%b} {d.year}</time>'


def render(data):
    jump, body = [], []
    for group in data["groups"]:
        count = len(group["studies"])
        jump.append(f'<a href="#{group["id"]}">{text(group["title"], 60)} ({count})</a>')
        rows = []
        for study in group["studies"]:
            name = study["path"].split("/")[-1]
            targets = [("Report", f'blob/{data["commit"]}/{study["path"]}/{study["report"]}'),
                       ("Data and programs", f'tree/{data["commit"]}/{study["path"]}')]
            if "pull" in study:
                targets.append((f'Review #{study["pull"]}', f'pull/{study["pull"]}'))
            links = [f'<a href="{REPOSITORY}/{target}" aria-label="{label}: {text(study["title"], 80)}">{label} '
                     f'<span aria-hidden="true">↗</span></a>' for label, target in targets]
            rows.append(f'<li id="{escape(name)}">{day(study["date"])}<h3>{text(study["title"], 80)}</h3>'
                        f'<div><p>{text(study["result"], 320)}</p><p class="st-links">{"".join(links)}</p></div></li>')
        story = group.get("story")
        more = f' <a href="{escape(story["page"])}">{text(story["label"], 40)}</a>' if story else ""
        body.append(f'<section class="st-group" id="{group["id"]}">\n<h2>{text(group["title"], 60)}</h2>\n'
                    f'<p>{text(group["intro"], 320)}{more}</p>\n<ul class="st-studies">\n' + "\n".join(rows) + "\n</ul>\n</section>")
    studies = [s for g in data["groups"] for s in g["studies"]]
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        count=len(studies), newest=day(max(s["date"] for s in studies)), jump="".join(jump), groups="\n".join(body))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare instead of writing")
    args = parser.parse_args(argv)
    try:
        page = render(load())
    except (ValueError, OSError, KeyError, TypeError) as error:
        return f"Study library: {error}"
    if args.check:
        if not PAGE.is_file() or PAGE.read_text(encoding="utf-8") != page:
            return "Study library: library.html is out of date. Run python3 -B tools/study_library.py"
        print(f"Study library lists all {len(packages())} study packages.")
    else:
        PAGE.write_text(page, encoding="utf-8")
        print(f"Wrote {PAGE.name} with {len(packages())} study packages.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
