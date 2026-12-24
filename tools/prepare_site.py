"""Copy the pages kept on main into a gh-pages folder and list every file there. Standard library only.

    git worktree add ../soul-pages gh-pages
    python3 -B tools/prepare_site.py ../soul-pages

It changes files only. You review, commit and push them. See docs/publishing.md.
"""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = "record-latest.sha256"
# On main a guide is a Markdown file. The website has a rendered copy next to it, named *.md.html.
GUIDE = re.compile(rb'(href="(?![a-z][a-z0-9+.-]*:)[^"#?]+\.md)(?=["#])')


def site_files(root=ROOT):
    """The files that are edited on main and published on gh-pages."""
    lines = (root / "tools/site-files.txt").read_text(encoding="utf-8").splitlines()
    names = [line for line in lines if line and not line.startswith("#")]
    if names != sorted(set(names)):
        raise ValueError("tools/site-files.txt must be sorted, without repeated lines")
    missing = [name for name in names if not (root / name).is_file()]
    if missing:
        raise ValueError("Listed in tools/site-files.txt but missing: " + ", ".join(missing))
    return names


def published(name, root=ROOT):
    """The bytes this file has on the website."""
    data = (root / name).read_bytes()
    return GUIDE.sub(rb"\1.html", data) if name.endswith(".html") else data


def inventory(folder):
    """One SHA-256 line for every file of the website except the list itself."""
    listed = subprocess.run(["git", "-C", str(folder), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            check=True, capture_output=True).stdout.decode().split("\0")
    names = sorted({name for name in listed if name and name != INVENTORY and (folder / name).is_file()})
    return "".join(f"{hashlib.sha256((folder / name).read_bytes()).hexdigest()}  {name}\n" for name in names)


def prepare(folder, root=ROOT):
    if not (folder / ".nojekyll").is_file() or not (folder / "index.html").is_file():
        raise ValueError(f"{folder} is not a checkout of gh-pages")
    changed = []
    for name in site_files(root):
        target, data = folder / name, published(name, root)
        if not target.is_file() or target.read_bytes() != data:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            changed.append(name)
    (folder / INVENTORY).write_text(inventory(folder), encoding="utf-8")
    return changed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="a checkout of the gh-pages branch")
    folder = parser.parse_args(argv).folder.resolve()
    try:
        changed = prepare(folder)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        return f"Could not prepare the website: {error}"
    print("\n".join(f"updated {name}" for name in changed) or "Every page was already up to date.")
    print(f"wrote {INVENTORY}\nNow check it: python3 -B tools/check_site.py --tree {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
