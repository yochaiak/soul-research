# Contribute to SOUL Research

**A clear disagreement is a contribution.** Yochai Akoka maintains SOUL independently. You can challenge a claim, clarify a message or test a boundary without funding the project or writing code. SOUL Research and SOUL Engine are available together. [SOULDEX](https://github.com/yochaiak/souldex-public) and [SOUL Compress](https://github.com/yochaiak/soul-compress) have their own repositories.

[Read the project](README.md) · [Review decisions](GOVERNANCE.md) · [Report privately](SECURITY.md) · [Support the work](SUPPORT.md)

## Start in five minutes

**Observe before you explain.** Open the [recorded audit](studies/learning/FINDINGS.md) and trace trial 131. Write down one fact learned from the lights and one rule supplied by the experimenter. Can another reader tell which is which?

A useful first report could start like this.

> Trial 131, recorded follow-up. At 32 observations, changing the target produced 48 mistakes. I first understood the distinction when…

Copy these fields into a local note. Replace the sample with your own observation. Keep negative results and incomplete attempts.

```text
Project, version and platform
Smallest synthetic input or study ID
Steps, in order
What I expected
What happened, including errors or withheld answers
One thing I would change
Checks I could not complete
```

## Choose a deeper task

- **Clarify one instruction.** Walk through the [first run](docs/first-run.md). Tell us which control or number first needed explanation and propose a single change a new reader can test.
- **Explain a refusal.** Follow batch 1, A to B, index 3 of the [64-setting study](studies/transfer/report.md). Trace why 16 answers remained unresolved. Cite the saved trial and the check you used.
- **Make a bad receipt fail visibly.** Add a synthetic regression in [test_browser.py](tests/test_browser.py) with one changed field, a valid control and the expected rejection. Keep the archived result intact.

## Where to take it

| You have | First step |
| --- | --- |
| A reproducible problem | Use the [problem form](https://github.com/yochaiak/soul-research/issues/new?template=problem.yml) in this repository. |
| Agreement, disagreement or an incomplete replay | Use the [reproduction form](https://github.com/yochaiak/soul-research/issues/new?template=reproduction.yml). Give the exact evidence, including failed checks. |
| A usage question | Check existing issues for related questions. Include a short example when asking for help. Identify Research in the subject. |
| A design proposal | Use the [design form](https://github.com/yochaiak/soul-research/issues/new?template=design.yml) before implementing a new dependency, target, incompatible contract or support commitment. |
| A sensitive finding | Stop public discussion and use [private reporting](SECURITY.md). |
| A concern about conduct | Follow the [conduct policy](CODE_OF_CONDUCT.md) privately. |

For a public report, choose a template in [GitHub Issues](https://github.com/yochaiak/soul-research/issues/new/choose). If the host is unavailable, keep a local patch and use the independently verified alternate contact in the release record when available. No account is needed to make the change locally.

Use the study ID, a synthetic fixture or a row number. Never include an entire private browser receipt. Strip personal paths, access details, user data, private receipts, full logs and credentials. Never attach production data. Give the precise revision, platform, prerequisites, ordered steps, expected behavior and what happened instead.

## Test the change

You can read [the full comparison](studies/learning/FINDINGS.md) without installing anything. The complete check needs Python 3.11+ and Node 24. Run these checks from the repository root.

```sh
python3.11 -B tools/check.py
```

For a fix, supply one failing case before, a passing case after and one adverse control. For prose, walk through the changed steps in a fresh directory. Include limitations, untested configurations and observed costs. State which checks you skipped and why. Keep archived inputs, failed trials and older conclusions intact. Link any correction to its original record and explain exactly what changes.

## Send one focused patch

1. Start a topic branch in a local checkout of the reviewed version. Preserve credit and notices. State the origin, version, license and build impact of every added input, including media.
2. Read the [Developer Certificate of Origin 1.1](https://developercertificate.org/). Sign off each contribution only if you can certify it. **Your name and email in a public commit and sign-off are persistent.** Choose suitable project contact details before committing.
3. Run `git diff --check` before staging selected files. Then run `git diff --cached --check`, inspect `git diff --cached`, then use `git commit -s` yourself. A sign-off is a contribution statement. It grants no authority to publish a release.
4. Submit a focused [pull request](.github/PULL_REQUEST_TEMPLATE.md) or use `git format-patch -1 --stdout > ../contribution.patch` for a single-commit offline handoff. Inspect metadata and content before sharing. In a full checkout, `python3 -B .github/check_dco.py "$(git rev-parse HEAD^)" "$(git rev-parse HEAD)"` checks the latest non-merge commit's sign-off after a parent exists.

Contributors keep their copyright. Submit under the receiving file’s terms. Original code uses [AGPL-3.0-only](LICENSE). Ask before contributing materials with unclear terms. No assignment or separate commercial grant is requested.

The founder may accept a change, ask for one revision, defer it with a condition for reconsideration or decline with a reason. Include a narrower counterexample to reopen a technical decision. Read [governance](GOVERNANCE.md) for credits, conflicts and queue limits.

## Check a recorded procedure

Choose a target in [the inquiry replay](questions.html). Read its six rows in [the trace export](data/questions.json). Compare the ordered addresses and counts to the interface. Submit the target ID, method, archive digest, browser and first differing position with a minimal test. Treat timing as a measurement of the original run. Keep new observations separate from the frozen records. Report confidential issues through [security](SECURITY.md). Contributions and sponsorship are independent.
