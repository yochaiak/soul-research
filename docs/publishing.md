# Publish the website

A release or a study is finished when visitors can find it. Use this list each time.

The pages in [`tools/site-files.txt`](../tools/site-files.txt) are edited on `main` and copied to the `gh-pages` branch, which GitHub shows at <https://yochaiak.github.io/soul-research/>. Everything else on `gh-pages` is archive: finished cycle pages, demos, downloads and rendered guides.

## What changed?

**A stable SOUL Engine release**

- [ ] `build.html`: version, three download links, install commands, the checks it passed, previous release. Run the install commands from the downloaded files.
- [ ] `index.html` and `projects.html`: every label marked `data-current="engine"`.
- [ ] `updates.html`: a new entry at the top with a link to the release, and the date in the heading.
- [ ] `data/public-roadmap.json`: the new tag and the current milestones. Then run `python3 -B tools/public-roadmap/build.py data/public-roadmap.json roadmap.html`.

**A SOULDEX Desktop release**

- [ ] `index.html` and `projects.html`: every label marked `data-current="souldex-desktop"`, and the links next to them.
- [ ] `updates.html`: a new entry with a link to the public release.

**A SOUL Compress release**

- [ ] `index.html`, `projects.html` and `compression.html`: every label marked `data-current="soul-compress"`, and the links next to them.
- [ ] If the measurements changed: the table in `compression.html#program`, and the short figures on `index.html`, `projects.html` and in `transfer.js`.
- [ ] `updates.html`: a new entry with a link to the release.

**A merged study**

- [ ] Commit the study first. Then add it to its group in `catalog/reproductions.json`, with one or two plain sentences. Name losses as clearly as gains.
- [ ] In the same file, set `commit` to the commit you just made. The links in the library lead to that exact version.
- [ ] Run `python3 -B tools/study_library.py`, and commit both files in the same pull request.
- [ ] `updates.html`: a new entry, or a sentence in the entry of its group. If the group has a story page, update that too.

**Every time**

- [ ] Check each number against its public source, and link to that source. Mention public repositories only.
- [ ] Update the [public roadmap issue #7](https://github.com/yochaiak/soul-research/issues/7) and the project boards.

## Publish

Merge the pull request first. Then prepare the website from an up-to-date `main`:

~~~sh
git fetch origin
git worktree add -B site-publish ../soul-pages origin/gh-pages
python3 -B tools/prepare_site.py ../soul-pages
python3 -B tools/check_site.py --tree ../soul-pages
~~~

Open the changed pages in a browser at phone and desktop width. If you edit a file in `../soul-pages` by hand, for example a rendered guide (`*.md.html`), run both commands again. Then commit and publish:

~~~sh
git -C ../soul-pages add -A
git -C ../soul-pages commit -s -m "Publish the website for …"
git -C ../soul-pages push origin HEAD:gh-pages
~~~

After a few minutes, start **[Website is current](https://github.com/yochaiak/soul-research/actions/workflows/site.yml)** with “Run workflow”. Remove the folder with `git worktree remove ../soul-pages`.

## When the check is red

The check runs every day and on demand. GitHub [notifies](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs) the person who last changed or enabled the schedule. The summary of the run lists what to fix:

| Message | What to do |
| --- | --- |
| “the latest … release is …” or “does not mention …” | Follow the list for that release. |
| “is on main but not on the website” | Add the study to the catalog and publish. |
| “is not the version on main” | Publish `main`. If somebody changed the website directly, copy that change to `main` first. |
| “links to …” | Repair the link, or replace it with an archived copy. |

Links that other websites refuse to show to a program are listed separately and do not fail the check. Open those by hand.

GitHub pauses scheduled runs of a public repository after 60 days without activity. A pause looks like silence, not like a red run. If the last run is older than a day, open the workflow and enable it again.
