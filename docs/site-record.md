# Website record · record-18.2

The [research timeline](../updates.html) runs through Cycle 18. This is an editorial edition, separate from the Engine API and the signed software releases. The current pages contain summaries and a recorded replay. Website changes do not update your software.

This edition connects [voluntary sponsorship](https://yochaiak.github.io/soul-research/support.html) across the site and repositories. The research findings are unchanged. The [preceding site tree](https://github.com/yochaiak/soul-research/tree/653a60c78d0f0cb9089313abfbbbd503c2a78d7b) and its [previous inventory](https://yochaiak.github.io/soul-research/record-18.1.sha256) remain available for comparison.

## Original signed snapshot · 20 December 2026

[Research v0.1.0](https://github.com/yochaiak/soul-research/releases/tag/v0.1.0) and [Engine v0.1.0](https://github.com/yochaiak/soul-engine/releases/tag/v0.1.0) preserve the original tags and all 35 files. Follow the [release procedure](../RELEASE.md) with trusted roots and authorization digests. Only that edition is covered by the signed SITE-FILES.json. Its [site ZIP](https://github.com/yochaiak/soul-research/releases/download/v0.1.0/SOUL-site-0.1.0.zip) has SHA-256 `3f00e417a022a64e3735493d0cdcd4a9b8c36537fdf7b26b73275e962c1606eb`. The original gh-pages commit is `1b666c545ebedd85e9772370f11a34ab04d6875d`. It contains 406 files and presents selected studies through Cycle 14.

## Verify the editorial edition

The site branch has a separate [inventory](https://yochaiak.github.io/soul-research/record-18.2.sha256) covering every tracked file except the inventory itself. An inventory obtained from the same host detects mismatches but cannot authenticate that host. Confirm the revision independently. From an existing clone, fetch the site branch, compare the displayed revision with the trusted one and verify that checkout. Use the saved revision if the branch has advanced.

~~~sh
git fetch origin gh-pages
git rev-parse FETCH_HEAD
git worktree add --detach ../soul-pages-review FETCH_HEAD
cd ../soul-pages-review
shasum -a 256 -c record-18.2.sha256
~~~

To check a live page, compare its downloaded bytes with its row in that same inventory. The site revision has its own Git history and carries no v0.1.0 signature. Retain the original ZIP and matching signed inventory together.
