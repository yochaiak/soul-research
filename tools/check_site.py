"""Check that the website is current and that its links work. Standard library only.

    python3 -B tools/check_site.py                    the live website
    python3 -B tools/check_site.py --tree FOLDER      a prepared gh-pages folder, before it is published

It fails when the website names an old release, leaves out a study that is on main, differs from the
pages on main, or has a broken link. How to fix each case: docs/publishing.md.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
import mimetypes
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urldefrag, urljoin, urlsplit
from urllib.request import Request, urlopen

from prepare_site import ROOT, published, site_files
from study_library import packages

SITE = "https://yochaiak.github.io/soul-research/"
OWN = ("https://github.com/yochaiak/", "https://yochaiak.github.io/")
# name on the page: (what people call it, repository, start of the tag)
RELEASES = {"engine": ("SOUL Engine", "yochaiak/soul-engine", "v"),
            "souldex-desktop": ("SOULDEX Desktop", "yochaiak/souldex-public", "desktop-v"),
            "soul-compress": ("SOUL Compress", "yochaiak/soul-compress", "v")}
LABELS = {"index.html": tuple(RELEASES), "projects.html": tuple(RELEASES), "build.html": ("engine",), "compression.html": ("soul-compress",)}
ENTRIES = {"updates.html": tuple(RELEASES), "roadmap.html": ("engine",)}
VERSION = re.compile(r"\d+\.\d+\.\d+")
# A file of this repository, in a fixed commit or on main. This checkout is main, or main with a pull request.
OURS = re.compile(r"https://github\.com/yochaiak/soul-research/(?:blob|tree)/([0-9a-f]{40}|main)/([^?#]+)")
# The unfinished source of soul-demo.html. Its links are written for the finished page.
SOURCES = {"demo/index.html"}
WAITS = (0, 4, 20, 60)


class Page(HTMLParser):
    """The links, anchors and version labels of one page."""

    def __init__(self, text):
        super().__init__()
        self.text, self.links, self.anchors, self.labels, self.label = text, [], {"", "top"}, [], None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.links += [attrs[key].strip() for key in ("href", "src", "poster") if attrs.get(key)]
        self.links += [part.split()[0] for part in (attrs.get("srcset") or "").split(",") if part.strip()]
        self.anchors |= {attrs[key] for key in ("id", "name") if attrs.get(key)}
        if "data-current" in attrs:
            self.label = [attrs["data-current"], ""]
            self.labels.append(self.label)

    handle_startendtag = handle_starttag

    def handle_data(self, data):
        if self.label:
            self.label[1] += data

    def handle_endtag(self, tag):
        self.label = None


def fetch(url, method="GET", headers=None, limit=None):
    """Return (status, body). Status 0 means that no server answered."""
    note = ""
    for wait in WAITS:
        time.sleep(wait)
        try:
            request = Request(url, method=method, headers={
                "User-Agent": f"soul-research website check (+{SITE})", "Accept": "text/html,*/*;q=0.8", **(headers or {})})
            with urlopen(request, timeout=30) as answer:
                return answer.status, answer.read(limit) if method == "GET" else b""
        except HTTPError as error:
            status, note = error.code, f"answered {error.code}"
            if status in (401, 403, 404, 405, 406, 410):
                return status, note
        except (URLError, OSError) as error:
            reason = getattr(error, "reason", error)
            status, note = 0, "no such host" if isinstance(reason, socket.gaierror) else f"no answer ({type(reason).__name__})"
    return status, note


class Live:
    """The published website."""

    def __init__(self, base=SITE):
        self.base = base

    def read(self, name, body):
        status, data = fetch(self.base + name, "GET" if body else "HEAD")
        return (data, "") if status == 200 else (None, data or f"answered {status}")


class Tree:
    """A folder with the files of the website."""

    def __init__(self, folder):
        self.base, self.folder = SITE, folder.resolve()

    def read(self, name, body):
        path = self.folder / unquote(name or "index.html")
        path = path / "index.html" if path.is_dir() else path
        if not path.is_file() or not path.resolve().is_relative_to(self.folder):
            return None, "does not exist"
        return path.read_bytes() if body else b"", ""


def newest(releases, prefix):
    """The highest stable version among GitHub releases whose tag starts with this prefix."""
    found = [r["tag_name"][len(prefix):] for r in releases
             if not r["draft"] and not r["prerelease"] and re.fullmatch(re.escape(prefix) + VERSION.pattern, r["tag_name"])]
    return max(found, key=lambda version: tuple(map(int, version.split(".")))) if found else None


def latest_releases():
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    current = {}
    for key, (name, repository, prefix) in RELEASES.items():
        status, body = fetch(f"https://api.github.com/repos/{repository}/releases?per_page=100", headers=headers)
        version = newest(json.loads(body), prefix) if status == 200 else None
        if not version:
            raise RuntimeError(f"Could not read the releases of {name}: {body if status != 200 else 'none found'}")
        current[key] = version
    return current


def crawl(site):
    """Follow every internal link from the home page. Return the pages, the broken links and the external links."""
    pages, seen, broken, external, anchors = {}, {"index.html"}, [], {}, []
    level = {"index.html": "index.html"}
    with ThreadPoolExecutor(8) as pool:
        while level:
            def load(name):
                kind = "text/html" if name.endswith("/") or not name else mimetypes.guess_type(urlsplit(name).path)[0]
                return kind == "text/html", site.read(name, kind == "text/html")
            answers = dict(zip(level, pool.map(load, level)))
            following = {}
            for name, (is_page, (data, note)) in answers.items():
                if data is None:
                    broken.append((level[name], name, note))
                    continue
                if not is_page or name in SOURCES:
                    continue
                page = pages[name] = Page(data.decode("utf-8", "replace"))
                for link in page.links:
                    target, anchor = urldefrag(urljoin(site.base + name, link))
                    if target.startswith(site.base):
                        inner = target[len(site.base):] or "index.html"
                        anchors.append((name, inner, unquote(anchor)))
                        if inner not in seen:
                            seen.add(inner)
                            following[inner] = name
                    elif target.startswith(("http://", "https://")):
                        external.setdefault(target, name)
                    elif not target.startswith(("data:", "mailto:")):
                        broken.append((name, link, "leaves the website"))
            level = following
    broken += [(name, f"{inner}#{anchor}", "has no such section") for name, inner, anchor in anchors
               if inner in pages and anchor not in pages[inner].anchors]
    return pages, sorted(set(broken)), external


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True).returncode == 0


def probe(url):
    """Return (state, note) for an external link. State is ok, broken or unclear."""
    ours = OURS.fullmatch(url)
    if ours:
        commit, path = "HEAD" if ours[1] == "main" else ours[1], unquote(ours[2]).rstrip("/")
        if git("cat-file", "-e", commit + "^{commit}"):
            return ("ok", "") if git("cat-file", "-e", f"{commit}:{path}") else ("broken", "is not in that version")
    status, note = fetch(url, limit=1)
    if 200 <= status < 300:
        return "ok", ""
    gone = status in (404, 410) or note == "no such host" or url.startswith(OWN)
    return "broken" if gone else "unclear", note


def probe_all(links):
    """Ask different hosts at the same time, but each host only one question at a time."""
    hosts = {}
    for url in sorted(links):
        hosts.setdefault(urlsplit(url).netloc, []).append(url)
    with ThreadPoolExecutor(12) as pool:
        groups = pool.map(lambda urls: [(url, *probe(url)) for url in urls], hosts.values())
        return [answer for group in groups for answer in group]


def check_releases(pages, current):
    problems = []
    for name, keys in LABELS.items():
        labels = pages[name].labels if name in pages else []
        for key in keys:
            if key not in [label[0] for label in labels]:
                problems.append(f"{name} does not say which {RELEASES[key][0]} release is current")
        for key, text in labels:
            if VERSION.findall(text) != [current.get(key)]:
                problems.append(f"{name} says “{' '.join(text.split())}”, but the latest {RELEASES[key][0]} release is {current[key]}"
                                if key in current else f"{name} has an unknown version label: {key}")
    for name, keys in ENTRIES.items():
        for key in keys:
            label, repository, prefix = RELEASES[key]
            link = f"https://github.com/{repository}/releases/tag/{prefix}{current[key]}"
            if name not in pages or link not in pages[name].links:
                problems.append(f"{name} does not mention {label} {current[key]}")
    guide = pages["build.html"].text if "build.html" in pages else ""
    offered = set(re.findall(r"soul-engine/releases/download/v([^/\"]+)/", guide)) | set(re.findall(r"SOUL-Engine-([\d.]+)-SOURCE", guide))
    problems += [f"build.html still offers files of SOUL Engine {version}" for version in sorted(offered - {current["engine"]})]
    if not offered:
        problems.append("build.html has no download of SOUL Engine")
    return problems


def check_studies(pages, studies):
    found = set()
    for name in ("library.html", "updates.html"):
        for link in pages[name].links if name in pages else []:
            ours = OURS.match(link)
            if ours:
                found.add("/".join(unquote(ours[2]).split("/")[:2]))
    return [f"The study {study} is on main but not on the website" for study in studies if study not in found]


def check(site, current, studies, files, probe_links=probe_all):
    """Return (problems, unclear, facts)."""
    pages, broken, external = crawl(site)
    problems = check_releases(pages, current) + check_studies(pages, studies)
    for name, wanted in files.items():
        data, note = site.read(name, True)
        if data != wanted:
            problems.append(f"{name} on the website is not the version on main" if data is not None else f"{name} on the website {note}")
    problems += [f"{page} links to {link}, which {note}" for page, link, note in broken]
    unclear = []
    for url, state, note in probe_links(external):
        if state != "ok":
            (problems if state == "broken" else unclear).append(f"{external[url]} links to {url}: {note}")
    facts = [f"Latest {RELEASES[key][0]} release: {version}" for key, version in current.items()]
    facts += [f"{len(studies)} studies on main", f"{len(files)} files compared with main",
              f"{len(pages)} pages and {len(external)} external links followed"]
    return problems, unclear, facts


def report(where, problems, unclear, facts):
    lines = [f"## Website check: {'behind or broken' if problems else 'current'}", "", where, ""]
    lines += [f"- {fact}" for fact in facts]
    if problems:
        lines += ["", f"### {len(problems)} to fix", ""] + [f"- {problem}" for problem in problems]
        lines += ["", "What to do: https://github.com/yochaiak/soul-research/blob/main/docs/publishing.md"]
    if unclear:
        lines += ["", f"### {len(unclear)} could not be confirmed", "",
                  "These other websites refused an automatic visit. This does not fail the check.", ""] + [f"- {item}" for item in unclear]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tree", type=Path, metavar="FOLDER", help="check this gh-pages folder instead of the live website")
    folder = parser.parse_args(argv).tree
    if folder and not (folder / "index.html").is_file():
        return f"{folder} is not a checkout of gh-pages"
    try:
        current = latest_releases()
    except (RuntimeError, ValueError) as error:
        return str(error)
    files = {name: published(name) for name in site_files()}
    result = check(Tree(folder) if folder else Live(), current, packages(), files)
    text = report(f"Prepared folder {folder.name}" if folder else SITE, *result)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            summary.write(text)
    if os.environ.get("GITHUB_ACTIONS"):
        for problem in result[0][:10]:
            print(f"::error title=Website check::{problem}")
    return 1 if result[0] else 0


if __name__ == "__main__":
    sys.exit(main())
