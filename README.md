![SOUL Research · Trial 131 had 96 correct predictions on a matched panel and 48 wrong on a switched panel](docs/brand/banner.svg)

# SOUL Research

## Where to find the latest work

- **Website:** the [research timeline](https://yochaiak.github.io/soul-research/updates.html) continues after Cycle 44. On 24 December 2026 it reached Cycle 94.
- **Later studies in this repository:** protocols, code and results are under [`reproductions/`](https://github.com/yochaiak/soul-research/tree/main/reproductions). They include the compression studies from [COMPRESS-001](https://github.com/yochaiak/soul-research/blob/main/reproductions/soul-compress-001/README.md) to [COMPRESS-018](https://github.com/yochaiak/soul-research/blob/main/reproductions/soul-compress-018/REPORT.md) and three studies on measured physical data: a [hydraulic rig](https://github.com/yochaiak/soul-research/blob/main/reproductions/soul-held-hydraulic-witnesses/README.md), a [mass comparison](https://github.com/yochaiak/soul-research/blob/main/reproductions/soul-physical-mass-witness/README.md) and [optical motion](https://github.com/yochaiak/soul-research/blob/main/reproductions/soul-time-local-motion-witness/README.md).
- **Overview:** [what the evidence supported on 22 December 2026](https://github.com/yochaiak/soul-research/blob/main/docs/CORE-EVIDENCE.md). That page is a dated record and is not updated.

## From the research record · Cycle 44

**[Can an early advantage survive the next task?](https://yochaiak.github.io/soul-research/cycle-44.html)** In all 12 comparisons in this model, the two histories finished the first task with the same intermediate. A head start still affected the total, but the entire difference came from that first stage.

[Explore the results](https://yochaiak.github.io/soul-research/cycle-44.html#walkthrough) · [Selected cases](catalog/cycle44.json) · [Cycle 43 shortcuts](cycle-43.html#walkthrough) · [Cycle 42 capture](cycle-42.html#walkthrough) · [Cycle 41 energy](cycle-41.html#walkthrough) · [Cycle 40 identity](cycle-40.html#walkthrough) · [Cycle 39 sharing](cycle-39.html#walkthrough) · [Cycle 38 reuse](cycle-38.html#walkthrough) · [Cycle 37 queries](cycle-37.html#walkthrough) · [Cycle 36 groups](cycle-36.html#walkthrough) · [Cycle 35 queries](cycle-35.html#walkthrough) · [Cycle 34 plans](cycle-34.html#walkthrough) · [Cycle 33 storage](cycle-33.html#walkthrough) · [Cycle 32 execution](cycle-32.html#walkthrough) · [Cycle 31 prediction](cycle-31.html#walkthrough) · [Cycle 30 shortcuts](cycle-30.html#walkthrough) · [Cycle 29 steps](cycle-29.html#walkthrough) · [Cycle 28 signs](cycle-28.html#walkthrough) · [Cycle 27 assignment](cycle-27.html#walkthrough) · [Cycle 26 memory](cycle-26.html#walkthrough) · [Cycle 25 routes](cycle-25.html#walkthrough) · [Cycle 24 costs](cycle-24.html#cost) · [Cycle 23 costs](cycle-23.html#cost) · [Cycle 22 costs](cycle-22.html#cost) · [Cycle 21 costs](cycle-21.html#cost) · [Cycle 20 discovery](cycle-20.html#cost) · [Cycle 19 removal](cycle-19.html#walkthrough) · [Cycle 18 proof](cycle-18.html#walkthrough) · [Timeline](updates.html) · [Limits](docs/CAPABILITIES.md)

[Research timeline](https://yochaiak.github.io/soul-research/updates.html) · [Original software release, 20 December 2026](https://github.com/yochaiak/soul-research/releases/tag/v0.1.0)

The signed [site archive](https://github.com/yochaiak/soul-research/releases/download/v0.1.0/SOUL-site-0.1.0.zip) preserves the 406-file edition through Cycle 14. Its signed inventory applies only to that snapshot. The cycle pages in this repository run through Cycle 44. The lab uses the module from Engine 0.1.0. Every later Engine release ships the same file, and the current release is [0.5.0](https://github.com/yochaiak/soul-engine/releases/tag/v0.5.0). [Check the edition with Cycle 44](docs/site-record.md).

[Try the experiment](https://yochaiak.github.io/soul-research/#experiment) · [Live lab](https://yochaiak.github.io/soul-research/soul-demo.html) · [SOUL Research v0.1.0](https://github.com/yochaiak/soul-research/releases/tag/v0.1.0) · [SOUL Engine](https://github.com/yochaiak/soul-engine)

**Can intelligence emerge from mathematics alone?** Yochai Akoka started SOUL as an independent, open-source investigation of that question. Here you can inspect a smaller result in full. One machine learns something about how switches interact. Another receives just four bytes and applies that knowledge to a different problem.

[Open the local lab](soul-demo.html) · [Browse all 256 histories](studies/learning/explore.html) · [Read the audit](studies/learning/FINDINGS.md) · [Contribute a check](CONTRIBUTING.md) · [Sponsor on GitHub](https://github.com/sponsors/yochaiak)

**Research and SOUL Engine were the first two releases.** Research supplies the evidence, controls and locally runnable lab. Engine supplies the portable learner. [SOULDEX](https://github.com/yochaiak/souldex-public) is a local application with its own releases. [SOUL Compress](https://github.com/yochaiak/soul-compress) is an experimental program that makes files smaller, and the Engine contributes nothing to it. No model weights, account or remote service are necessary for this experiment.

[Open the interactive story](index.html#experiment) · [The cost of learning](payback.html) · [Four document requests](retrieval.html)

## When does learning pay off?

[Compare two recorded Cycle 14 cohorts](payback.html#proofs) and erase the acquired rules. Paired proof saved about 31% of total CPU against matched direct verification in each cohort. A conventional adaptive alternative won the first, and paired proof won the second. Try reordering terms to see a loss in both. The [methods and limitations](docs/CAPABILITIES.md#cycle-14) distinguish these results from application timings.

## What should a machine ask next?

[Play the recorded inquiry study](questions.html) · [Inspect all 960 method traces](data/questions.json) · [Read the study limits](questions.html#limits)

In a separate experiment, five programs acquired from earlier examples chose addresses differently from every supplied complete menu program on the observed contexts. On 160 targets they used 7,474 observations, a 6.8% saving against erasure at 8,020. The later conventional menu used 7,878, pooled synthesis 7,549 and swapped donors 8,205. At equivalent coverage, lifetime CPU was 490.386 ms for acquired procedures, 12.469 ms for the menu and 5.891 ms for direct computation. The language, search budget, verification and stopping rule came from the designers. This bounded result leaves spontaneous learning, scientific novelty and general superiority open.

The [Word calculation records](word.html) document a separate conventional route in SOULDEX 0.73.0. No acquired procedure was used for those calculations.

## Start with recorded trial 131

From the extracted `soul-research` directory, use Python 3.11+ to read the archived result.

```sh
python3.11 -B examples/read_trial.py 131
```

| Same four bytes · 32 target observations | Right | Wrong | Withheld |
| --- | ---: | ---: | ---: |
| The new panel uses the expected interaction sizes | 96 | 0 | 0 |
| A new panel uses triples in place of pairs | 48 | 48 | 0 |

In the [recorded replay](studies/learning/explore.html), select **131**. The first seven lessons show only single-switch effects. Lesson eight reveals a pair effect. After nine lessons the message is `01 07 09 06`. Read it as format 1, seven switches, nine lessons and a mask allowing single switches and pairs. The message says nothing about **which** pair mattered.

The receiver assumes these sizes apply again. The changed panel shows how costly that assumption can be. We chose this trial because the contrast is clear. The [complete comparison](studies/learning/FINDINGS.md) includes every failure. A conventional learner with the same prior information matches the predictions.

## Generate a fresh experiment

Open `soul-demo.html` in a modern browser. If your browser blocks local workers, run `python3 -B tools/preview.py` in the extracted directory and open the address it prints. Stop with Control-C. Keep the page local. GitHub’s file viewer displays the source.

1. Choose **Begin experiment**. Inspect the effects in the lesson and the four bytes that can travel.
2. Transfer the lesson. Only then generate the target and reveal the results.
3. Remove the lesson. Compare the same observations with the conventional solution. Save a receipt and [check the verdict](docs/browser-verifier.md).

[Five-minute guide](docs/first-run.md) · [Run offline checks](docs/reproduction.md) · [Where it fails](docs/limitations.md) · [Trace the research](docs/lineage.md)

![Recorded SOUL lab with the handoff committed before the target exists](media/handoff.png)

## Compare the studies

These earlier studies used a different design. The experimenter selected a relevant history. The opposite-family rule also let a solver deduce the donor’s class from the receiver’s own history. A complete panel requires all unseen predictions to be correct.

| Recorded native study | Imported | Ordinary solver given both possible families, no history | Ordinary solver given the same profile |
| --- | ---: | ---: | ---: |
| [64 settings observed](studies/transfer/report.md) | 255/256 | 255/256 | 255/256 |
| [32 settings observed](studies/budget/report.md) | 95/256 | 32/256 | 95/256 |

The second study was designed after the first result. All 63 additional successes at 32 observations came from pair effects. Neither solver completed a triple-effect panel at that budget. Browser trials are fresh illustrations and stay outside both counts.

### When the first lesson is incomplete

[The full learning audit](studies/learning/FINDINGS.md) preserves the original shortcut and a separate follow-up with independently assigned histories. At 32 observations the nine-lesson receiver solved 81 of 256 matched panels. It produced 11,135 correct answers, no errors and 13,441 refusals. The conventional learner recovered identical predictions using half the source readings and a known degree bound. A target-only likelihood method solved 87 panels and made 531 errors. Switching the target family left the imported copy with zero complete solutions and 642 errors. These results measure a specific controlled transfer.

The [audit reader](tools/check_learning.py) checks the archived follow-up. A fresh run of the browser lab does not recreate trial 131.

## When does learning pay for itself?

Explore [896 recorded requests](payback.html#cycle12) in Cycle 12. Verified reuse achieved a 3.51× speedup over the best fixed exact method. The conventional adaptive learner was faster still. Peak logical storage fell 96.5% relative to V1. In a separate operator study, checking each input raised valid nonzero transfers from 30 to 90. The [capability matrix](docs/CAPABILITIES.md) includes the shorter negative study and the exact earlier comparisons.

## A second experiment you can repeat

In **Order study**, shuffle symbols within each column. In the first example the second column contains the same five symbols before and after the shuffle.

```text
Original     4 → 4 → 5 → 4 → 0     outlet 2
Shuffled     0 → 4 → 5 → 4 → 4     outlet 1
```

Across 256 fresh worlds, 1,536 of 1,536 original outlets matched the target. Shuffling left 603 matches. A commuting rule preserved every answer. Reading can erase the material, and direct computation used half as many group operations. [Inspect the rule and the recorded worlds](docs/order.md).

## Verify locally

[Choose the right source](docs/reproduction.md#choose-your-source) for a recorded result. A [current Research ZIP](https://github.com/yochaiak/soul-research/archive/refs/heads/main.zip) includes the checks for Cycles 19–44. The signed v0.1.0 kit preserves the original lab. You can [rebuild and compare the page](docs/reproduction.md#rebuild-the-lab-from-a-local-copy) with Python alone.

Run the complete offline suite with Python 3.11+ and Node 24 using `python3.11 -B tools/check.py`. It replays the remapped Engine module against 552 native trials, rebuilds the lab, checks saved receipts and repeats the material study.

From this directory, on a Unix system with Python 3.11 or later, run the following with the standard library. These checks need no Engine checkout or online service.

```sh
python3.11 -B tools/check_catalog.py --regrade
python3.11 -B tools/replay.py cycle7-emergence
```

The first command checks the [catalog](catalog/studies.json) and recomputes both panel grades from the recorded synthetic evidence. The second regenerates the order study and independently audits 3,104 trials. See [reproduction](docs/reproduction.md) for browser receipts, native execution and build requirements.

## Find your way through the evidence

[Project home](index.html) · [Capability guide](docs/CAPABILITIES.md) · [Notation](docs/TEACHING.md) · [Walkthrough film](media/transfer.mp4) · [Transcript](media/transcript.md) · [Architecture](docs/ARCHITECTURE.md)

## Help check the result

Try to break the claim with a new controlled comparison. Keep the test separate from its development examples. A reproducible failure is a useful contribution.

[Corrections](docs/corrections.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Support](SUPPORT.md) · [License](LICENSE) · [Notices](THIRD_PARTY_NOTICES.md)

## Keep SOUL independent

I’m Yochai Akoka. I maintain SOUL independently so you can repeat a study, challenge a result or publish a careful negative result. Sponsorship gives me time for that work. The code and evidence are open to everyone.

[Monthly support](https://github.com/sponsors/yochaiak?frequency=recurring) · [Give once](https://github.com/sponsors/yochaiak?frequency=one-time) · [Sponsor as an organization](https://yochaiak.github.io/soul-research/support.html#organization) · [How support helps](https://yochaiak.github.io/soul-research/support.html)
