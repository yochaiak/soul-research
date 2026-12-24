"""Render approved public GitHub roadmap metadata as a static site page."""

import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from string import Template
from urllib.parse import quote


PROJECTS = {"soul-engine": "SOUL Engine", "soul-research": "SOUL Research"}
STATES = {"open": "Open", "closed": "Closed"}
RELEASE_KINDS = {"stable": "Stable", "prerelease": "Prerelease"}


def record(value, required, optional=()):
    if not isinstance(value, dict) or set(required) - value.keys() or value.keys() - set(required) - set(optional):
        raise ValueError("Unexpected or missing public snapshot fields")
    return value


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def entries(value):
    if not isinstance(value, list):
        raise ValueError("Expected a list of public records")
    return value


def page_text(value, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError("Invalid public text length")
    if any(not part.isprintable() and part not in "\n\r\t" for part in value):
        raise ValueError("Unexpected control characters in public text")
    normalized = " ".join(value.split())
    if not normalized:
        raise ValueError("Public text must be nonempty")
    return escape(normalized)


def nonzero_number(value, seen):
    if type(value) is not int or value < 1 or value in seen:
        raise ValueError("Expected a unique positive GitHub number")
    seen.add(value)
    return value


def iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected a calendar date in YYYY-MM-DD format")
    return date.fromisoformat(value).isoformat()


def member(value, allowed):
    if not isinstance(value, str) or value not in allowed:
        raise ValueError("Unexpected public snapshot category")
    return value


def release_list(base, releases):
    links = []
    seen = set()
    for raw in entries(releases):
        item = record(raw, ("tag", "kind"))
        tag = item["tag"]
        if not isinstance(tag, str) or len(tag) > 64 or not re.fullmatch(
            r"v[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?", tag
        ) or tag in seen:
            raise ValueError("Expected a distinct version tag")
        seen.add(tag)
        kind = RELEASE_KINDS[member(item["kind"], RELEASE_KINDS)]
        url = f"{base}/releases/tag/{quote(tag, safe='')}"
        links.append(f'<li><a href="{url}">{tag}</a> · {kind}</li>')
    if links:
        return '<ul>\n' + '\n'.join(links) + '\n</ul>'
    return "<p>No release is listed in this snapshot.</p>"


def issue_list(base, issues, seen):
    labels = []
    opened = 0
    for raw in entries(issues):
        issue = record(raw, ("number", "title", "state"))
        number = nonzero_number(issue["number"], seen)
        title = page_text(issue["title"], 256)
        state = member(issue["state"], STATES)
        opened += state == "open"
        url = f"{base}/issues/{number}"
        labels.append(f'<li><a href="{url}">#{number} {title}</a> · {STATES[state]}</li>')
    if not labels:
        return "", 0
    issue_word = "issue" if len(labels) == 1 else "issues"
    linked_issues = "\n".join(labels)
    details = (
        f"<details><summary>{len(labels)} listed {issue_word} · {opened} open</summary>\n"
        f"<ul>\n{linked_issues}\n</ul></details>"
    )
    return details, opened


def milestone_section(repo, base, raw, seen_milestones, seen_issues):
    item = record(raw, ("number", "title", "state", "due_on", "issues"), ("summary",))
    number = nonzero_number(item["number"], seen_milestones)
    title = page_text(item["title"], 255)
    state = member(item["state"], STATES)
    due = item["due_on"]
    timing = ""
    if due is not None:
        due = iso_date(due)
        timing = f' · GitHub target <time datetime="{due}">{due}</time>'
    summary = f'<p>{page_text(item["summary"], 1000)}</p>' if "summary" in item else ""
    tasks, opened = issue_list(base, item["issues"], seen_issues)
    anchor = f"{repo}-milestone-{number}"
    section = f"""<section aria-labelledby="{anchor}">
  <h3 id="{anchor}"><a href="{base}/milestone/{number}">{title}</a></h3>
  <p>{STATES[state]}{timing}</p>
  {summary}
  {tasks}
</section>"""
    return section, state == "open", opened


def repository_section(raw, seen_repos):
    item = record(raw, ("repository", "releases", "milestones"), ("unassigned_issues",))
    repo = member(item["repository"], PROJECTS)
    if repo in seen_repos:
        raise ValueError("Duplicate repository")
    seen_repos.add(repo)
    project = PROJECTS[repo]
    base = f"https://github.com/yochaiak/{repo}"
    releases = release_list(base, item["releases"])
    sections = []
    open_milestones = 0
    open_issues = 0
    seen_milestones, seen_issues = set(), set()
    for milestone in entries(item["milestones"]):
        section, is_open, opened = milestone_section(repo, base, milestone, seen_milestones, seen_issues)
        sections.append(section)
        open_milestones += is_open
        open_issues += opened
    if not sections:
        sections.append("<p>No milestone is listed in this snapshot.</p>")
    loose, opened = issue_list(base, item.get("unassigned_issues", []), seen_issues)
    open_issues += opened
    if loose:
        sections.append(f'<section aria-labelledby="{repo}-unassigned">'
                        f'<h3 id="{repo}-unassigned">Work without a milestone</h3>\n{loose}</section>')
    milestone_word = "milestone" if open_milestones == 1 else "milestones"
    issue_word = "issue" if open_issues == 1 else "issues"
    milestones = "\n".join(sections)
    section = f"""<section class="rec-pair" aria-labelledby="{repo}">
  <div>
    <h2 id="{repo}">{project}</h2>
    <p>{open_milestones} open {milestone_word} · {open_issues} listed open {issue_word}</p>
    <div class="rec-links"><a href="{base}/milestones">GitHub milestones</a><a href="{base}/issues">GitHub issues</a></div>
  </div>
  <div>
    <section aria-labelledby="{repo}-releases">
      <h3 id="{repo}-releases">Available releases</h3>
      {releases}
    </section>
    {milestones}
  </div>
</section>"""
    return f'<a href="#{repo}">{project}</a>', section


def render(snapshot):
    top = record(snapshot, ("schema_version", "as_of", "repositories"))
    if type(top["schema_version"]) is not int or top["schema_version"] != 1:
        raise ValueError("Unsupported roadmap snapshot format")
    as_of = iso_date(top["as_of"])
    seen = set()
    navigation, sections = [], []
    for raw in entries(top["repositories"]):
        link, section = repository_section(raw, seen)
        navigation.append(link)
        sections.append(section)
    section_index = ""
    if navigation:
        section_index = '<nav class="rec-nav" aria-label="Roadmap sections">' + ''.join(navigation) + "</nav>"
    if not sections:
        sections.append('<p class="rec-tail">No public roadmap records are listed in this snapshot.</p>')
    template = Template(Path(__file__).with_name("roadmap.template.html").read_text(encoding="utf-8"))
    return template.substitute(as_of=as_of, section_index=section_index, repositories="\n".join(sections))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        with args.snapshot.open("rb") as source:
            data = source.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise ValueError("Public snapshot exceeds 1 MiB")
        snapshot = json.loads(data, object_pairs_hook=unique_keys)
        result = render(snapshot)
        if args.snapshot.resolve() == args.output.resolve():
            raise ValueError("Output and snapshot must use different paths")
        with args.output.open("w", encoding="utf-8", newline="\n") as output:
            output.write(result)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(2, f"Roadmap build failed: {error}\n")


if __name__ == "__main__":
    main()
