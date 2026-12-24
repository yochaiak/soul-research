# Releasing SOUL Research

The local check is the same check used for a proposed change. The workflow has read-only repository access. The manual action also builds two source archives and compares them. No workflow holds a production key, publishes or deploys anything.

```sh
python3.11 -B tools/check.py
python3.11 -B tools/source_kit.py ../SOURCE.tar.gz
```

Use a clean Git checkout. The destination must be absent. The archive command packages every tracked file in that checkout. For a byte comparison with the signed v0.1.0 source, use the original Research revision `661a7246cbdf965dbd133c6cc8acd8f726377a86` and its release tooling. A later editorial branch has different contents. Two matching archives from that branch check local repeatability only. A GitHub-generated ZIP lacks the Git index needed by this command.

Inspect the complete list with `tar -tzf ../SOURCE.tar.gz` before extracting into an empty directory. Compare the digest with independently authenticated release metadata. Production signing belongs to the maintainer. Preserve the exact source archive, lockfiles, notices, receipts and checks together. Never overwrite published versions. Withdraw an affected version, identify the bad digest, describe the safe action and publish a distinct corrected version.

Research carries the matching Engine source in [artifacts](artifacts/soul-engine-source.tar.gz). Compare with the paired Engine source archive, rebuild the module and verify the bundled HTML. The downloadable HTML must travel with its notices and matching sources.

## Maintenance

Read [security guidance](SECURITY.md) before sharing a report. Review grouped updates and changes to CI permissions with the same care as release code. If the current signer or distribution host becomes suspect, stop relying on it until the recovery authority authenticates the replacement on an independent channel.

## Verify 0.1.0 and its companion

Retrieve the named assets from [SOUL Engine](https://github.com/yochaiak/soul-engine/releases/tag/v0.1.0) and [SOUL Research](https://github.com/yochaiak/soul-research/releases/tag/v0.1.0). Save each set in a separate directory named for the project under `signed/`. Keep the two host-generated source links outside these directories. For each project, put `AUTHORIZATION.json` and `AUTHORIZATION.json.sig` in its own directory under `policies/`. Obtain the two trusted recovery public keys and latest authorization digests through a separate authenticated channel. Use the files `public/soul-engine-root.pub` and `public/soul-research-root.pub`. Verify the tool itself independently before running it.

With Python 3.11 and OpenSSH, repeat this check in the parent directory for each project. The example sets the product for SOUL Research. Set `PIN` to that project's independently confirmed SHA-256 of AUTHORIZATION.json.

~~~sh
project=soul-research
python3.11 -IBS tools/release.py verify "signed/$project" --root "public/$project-root.pub" --policy "policies/$project" --pin "$PIN" --product "$project" --version 0.1.0 --sequence 1 --epoch 1
~~~

Use independently authenticated copies of both release guides. Compare each verified `PAIR.json` with its companion. Both must list the same two source digests and two ZIP digests. `SOURCE.tar.gz` in each release corresponds to its named project tarball. Check only the original 406-file site ZIP against the verified `SITE-FILES.json`. Later [research editions](https://yochaiak.github.io/soul-research/docs/site-record.md.html) have separate inventories. Stop if the verification fails, trust has expired or either product, version or source differs.

## Research record

[Research timeline](https://yochaiak.github.io/soul-research/updates.html) · [Original software release, 20 December 2026](https://github.com/yochaiak/soul-research/releases/tag/v0.1.0)

The signed [site archive](https://github.com/yochaiak/soul-research/releases/download/v0.1.0/SOUL-site-0.1.0.zip) preserves the 406-file edition through Cycle 14. Its signed inventory applies only to that snapshot. The cycle pages in this repository run through Cycle 44. The lab uses the module from Engine 0.1.0. Every later Engine release ships the same file, and the current release is [0.5.0](https://github.com/yochaiak/soul-engine/releases/tag/v0.5.0). [Check the edition with Cycle 44](docs/site-record.md).
