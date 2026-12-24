# Reproduce a result

Work from the Research root. Use Python 3.11 or later on Unix for the panel tools. The native studies used CPython 3.14.6 on arm64 macOS. Preserve recorded files, original line endings and Python assertions. The checks use the standard library.

**Studies through Cycle 44** · [Cycle 15](../cycle-15.html) · [Cycle 16](../cycle-16.html) · [Cycle 17](../cycle-17.html) · [Cycle 18](../cycle-18.html) · [Cycle 19](../cycle-19.html) · [Cycle 20](../cycle-20.html) · [Cycle 21](../cycle-21.html) · [Cycle 22](../cycle-22.html) · [Cycle 23](../cycle-23.html) · [Cycle 24](../cycle-24.html) · [Cycle 25](../cycle-25.html) · [Cycle 26](../cycle-26.html) · [Cycle 27](../cycle-27.html) · [Cycle 28](../cycle-28.html) · [Cycle 29](../cycle-29.html) · [Cycle 30](../cycle-30.html) · [Cycle 31](../cycle-31.html) · [Cycle 32](../cycle-32.html) · [Cycle 33](../cycle-33.html) · [Cycle 34](../cycle-34.html) · [Cycle 35](../cycle-35.html) · [Cycle 36](../cycle-36.html) · [Cycle 37](../cycle-37.html) · [Cycle 38](../cycle-38.html) · [Cycle 39](../cycle-39.html) · [Cycle 40](../cycle-40.html) · [Cycle 41](../cycle-41.html) · [Cycle 42](../cycle-42.html) · [Cycle 43](../cycle-43.html) · [Cycle 44](../cycle-44.html) · [Earlier studies](earlier.md) · [Website editions](site-record.md)

## Choose your source

For the studies on this page, [download the Research main branch](https://github.com/yochaiak/soul-research/archive/refs/heads/main.zip) and extract it. Open a terminal inside the extracted folder, usually `soul-research-main`. You should see `catalog`, `tools` and `soul-demo.html`. A clone works too. For a repeatable comparison, save the revision and use that same copy throughout.

The [signed v0.1.0 source](https://github.com/yochaiak/soul-research/releases/tag/v0.1.0) preserves the earlier studies through Cycle 14. Its checker predates the Cycle 19 option. If the command below reports an unknown option, check which copy you opened. Keep the release unchanged in its own folder.

The studies after Cycle 44 have their own instructions. They are in the folders under [`reproductions/`](https://github.com/yochaiak/soul-research/tree/main/reproductions), for example [COMPRESS-017](https://github.com/yochaiak/soul-research/blob/main/reproductions/soul-compress-017/REPORT.md).

## Inspect the later research record

In [Cycle 44](../cycle-44.html#walkthrough), compare one ready catalyst with two in each case. Find the one example in which the two costs both fall. The [selected cases](../catalog/cycle44.json) include [conventional controls and limits](../cycle-44.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-44
~~~

The check uses results from an exact model. The original test systems and grading programs remain private.

In [Cycle 43](../cycle-43.html#walkthrough), take the reciprocal of −1/2 twice. Try the same thing at zero and find the first step that fails. The [selected cases](../catalog/cycle43.json) include [conventional controls and limits](../cycle-43.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-43
~~~

The check uses recorded values and refusals. The original test systems and grading programs remain private.

In [Cycle 42](../cycle-42.html#walkthrough), change the capture rate and compare the two modeled costs. Check why 45 unchanged controls must be counted separately from the 135 increased rates. The [selected calculations](../catalog/cycle42.json) include [conventional controls and limits](../cycle-42.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-42
~~~

The check uses recorded model calculations. The original test systems and grading programs remain private.

In [Cycle 41](../cycle-41.html#walkthrough), compare the extra energy lost after two histories, then account for the cost of the histories themselves. See what happens when all reflected energy is recovered. The [selected measurements](../catalog/cycle41.json) include [conventional controls and limits](../cycle-41.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-41
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 40](../cycle-40.html#walkthrough), compare the two paths at zero and follow the distinct count up to nine. Check what survives a changed answer at nine and what happens when an intermediate value overflows. The [selected measurements](../catalog/cycle40.json) include [conventional controls and limits](../cycle-40.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-40
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 39](../cycle-39.html#walkthrough), compare direct search with a plan prepared for each search and a plan reused across 128 searches. Check the three losses alongside the win. The [selected measurements](../catalog/cycle39.json) include [conventional controls and limits](../cycle-39.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-39
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 38](../cycle-38.html#walkthrough), evaluate all 53 held fractions on two tasks. Compare the prediction at input 2 with the later observation. The [selected measurements](../catalog/cycle38.json) include [conventional controls and limits](../cycle-38.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-38
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 37](../cycle-37.html#walkthrough), check all six pairs. Compare the two median times, then calculate a percentage for every pair before taking the middle value. The [selected measurements](../catalog/cycle37.json) include [conventional controls and limits](../cycle-37.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-37
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 36](../cycle-36.html#walkthrough), check the three pairs for each input. Compare the median elapsed times and peak memory separately. The difference in time to first result uses unrounded values. The [selected measurements](../catalog/cycle36.json) include [conventional controls and limits](../cycle-36.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-36
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 35](../cycle-35.html#walkthrough), compare the two routes in each pair. Check the six elapsed times before calculating the ratio of medians. The [selected measurements](../catalog/cycle35.json) include [conventional controls and limits](../cycle-35.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-35
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 34](../cycle-34.html#walkthrough), compare all three outcomes. Then inspect the two refusals and check how the scoring program handled them. The [selected measurements](../catalog/cycle34.json) include [conventional controls and limits](../cycle-34.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-34
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 33](../cycle-33.html#walkthrough), compare planning from scratch with the cost of keeping and selecting plans. Check the assumptions before interpreting the projected savings. The [selected measurements](../catalog/cycle33.json) include [conventional controls and limits](../cycle-33.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-33
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 32](../cycle-32.html#walkthrough), compare the number of arithmetic operations with the CPU time for each request. Then compare the total cost against the strongest eligible strategy. The [selected measurements](../catalog/cycle32.json) include [conventional controls and limits](../cycle-32.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-32
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 31](../cycle-31.html#walkthrough), compare the later predictions with and without exchanges. Separate actual outcomes from probabilities under the known law. The [selected measurements](../catalog/cycle31.json) include [conventional controls and limits](../cycle-31.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-31
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 30](../cycle-30.html#walkthrough), compare an unchanged stretch with one that needs frequent revision. Subtract the entire shortcut cost from the direct cost in each example. The [selected measurements](../catalog/cycle30.json) also include [stronger comparisons and later requests](../cycle-30.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-30
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 29](../cycle-29.html#walkthrough), compare the number of operations with the time for the whole run. Check which conventional method provides the comparison for each measurement. The [selected measurements](../catalog/cycle29.json) separate the calculation profiles from [local composition](../cycle-29.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-29
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 28](../cycle-28.html#walkthrough), follow a root as its interval changes. Compare the total cost with the fastest conventional solver given the same prior outputs. The [selected measurements](../catalog/cycle28.json) separate the polynomial tasks from [signed-digit arithmetic](../cycle-28.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-28
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 27](../cycle-27.html#walkthrough), compare the old assignment with the new optimum, then check whether using the old proof saved CPU time. The [selected measurements](../catalog/cycle27.json) separate the assignment tasks from [memory on a line](../cycle-27.html#controls). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-27
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 26](../cycle-26.html#walkthrough), add update, exchange and readout costs for the same 96 inputs. The two totals already include the preceding steps. Compare the [selected measurements](../catalog/cycle26.json) and the separate [proof timings](../cycle-26.html#cost). Use the current Research source checkout.

~~~sh
python3.11 -B tools/check_catalog.py --explain-26
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 25](../cycle-25.html#walkthrough), compare the first 17 packets and the last 48. Packet 17 belongs to the first total. Check the [selected observations](../catalog/cycle25.json) for both groups. Compare CPU medians and means, then inspect the separate [matrix study](../cycle-25.html#cost). The diagnostic percentages use sums of version medians.

~~~sh
python3.11 -B tools/check_catalog.py --explain-25
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 24](../cycle-24.html#walkthrough), switch between three recorded comparisons. Start with two methods that already paid for the same factors. Then include the cost of choosing a method and finally the cost of building the native code. Compare the [complete costs](../cycle-24.html#cost) across both cohorts. Recompute the arithmetic in the [selected observations](../catalog/cycle24.json) using a current source copy.

~~~sh
python3.11 -B tools/check_catalog.py --explain-24
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 23](../cycle-23.html#walkthrough), count terms in one verified change to an integer matrix. Inspect the recorded execution costs and fallback paths. Compare the [complete costs](../cycle-23.html#cost) across both cohorts. Recompute the arithmetic in the [selected observations](../catalog/cycle23.json) using a current source copy.

~~~sh
python3.11 -B tools/check_catalog.py --explain-23
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 22](../cycle-22.html#walkthrough), compare a recorded proof with direct verification. Inspect a conflict and a word that fails on a new version. Compare the [complete costs](../cycle-22.html#cost) across both cohorts. Recompute the arithmetic in the [selected observations](../catalog/cycle22.json) using a current source copy.

~~~sh
python3.11 -B tools/check_catalog.py --explain-22
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

In [Cycle 21](../cycle-21.html#walkthrough), remove the earlier test and then restore it. Compare the fresh calculation with the guided match. In [the costs](../cycle-21.html#cost), change the baseline. Recompute the arithmetic in the [selected observations](../catalog/cycle21.json) using a current source copy.

~~~sh
python3.11 -B tools/check_catalog.py --explain-21
~~~

The check uses recorded measurements. The original test systems and grading programs remain private.

Open [Cycle 20](../cycle-20.html#walkthrough). Remove a parent, restore it and compare raw search. Then [change the recorded continuation](../cycle-20.html#decision). Check the [selected measurements](../catalog/cycle20.json) with the command below. It recomputes the displayed arithmetic, including how higher discovery rates coexist with higher total costs. It cannot repeat private experiments or regenerate uncertainty intervals.

~~~sh
python3.11 -B tools/check_catalog.py --explain-20
~~~

Run `python3.11 -B tools/check_catalog.py` from this Research checkout. It verifies the original ledger separately, then checks the later extracts, counts, control ratios and links to each study. The JSON fields give CPU in milliseconds unless the factor diagnostic explicitly says microseconds. Its arrays are ordered target only, then with source. The cost table reports one median per panel. No arithmetic on summaries reruns the original studies.

Open [the Cycle 19 replay](../cycle-19.html#walkthrough). Remove P, remove Q, delete two unused rules and restore both parents. The buttons select recorded results. The displayed expansion lets you verify the identity by hand. The [extract](../catalog/cycle19.json) includes the trigger checks in microseconds and separate continuation times in milliseconds. In the trigger data, parent 0 means P and parent 1 means Q. The matched deletion in that one task removes two unused rules. The separate continuation control removes one rule at the start and can change the subsequent course of the search.

To see the arithmetic on your machine, run this from the Research root with Python 3.11 or later. It needs no packages, network or Engine installation.

~~~sh
python3.11 -B tools/check_catalog.py --explain-19
~~~

Look for the two rates, the paired intervals and the additional cost over each baseline. The last line should say that the registered rate test failed. That is the recorded outcome of the study. A successful catalog check exits with code zero.

For each cohort divide the later-used class count by total CPU in seconds. For example, the repeat compares 25 ÷ 0.187543 with 20 ÷ 0.180004. The catalog checker verifies the ratios, denominators and signs of the reported bounds. Rebuilding the intervals requires the original paired histories. Those histories, the full graders and operational records remain unavailable in this edition.

Open [the recorded proof](../cycle-18.html#walkthrough) locally. Choose **Reuse**, disable discovery and compare the recorded work. In **Test**, question the proposed rule. The three examples and controls work offline. The complete generators, hidden inputs, application and physical experiments are outside this distribution. The [live switch lab](../soul-demo.html) runs a different experiment.

## Regrade without an Engine installation

```sh
python3.11 -B tools/check_catalog.py
python3.11 -B tools/check_catalog.py --regrade
```

The first command checks [17 catalog entries](../catalog/studies.json), file digests and selected historical totals. A ledger entry identifies a prior source. Only included evidence can be checked here. The second command additionally grades the [primary receipt](../studies/transfer/formal-01/receipt.json) and the [secondary trials](../studies/budget/formal/trials.jsonl). Expect 296 primary records including 40 challenges, then 256 secondary records. This route runs the original grade functions. It cannot attest the original process, its timing, the chronology of commitments or the identity of a separate local Engine build.

To check just the primary file, use the native receipt verifier.

```sh
python3.11 -B tools/verify_transfer.py studies/transfer/formal-01/receipt.json
```

Follow one case through the [primary journal](../studies/transfer/formal-01/journal.jsonl), [trials](../studies/transfer/formal-01/trials.jsonl) and [summary](../studies/transfer/formal-01/summary.json). Start with batch 1, A to B, index 3. Only 42 of 43 independent coefficients were determined. The recipient answered 48 hidden settings and withheld 16. For the extension use its own [registration](../studies/budget/registration.json), [journal](../studies/budget/formal/journal.jsonl) and [summary](../studies/budget/formal/summary.json).

## Regenerate the order study

```sh
python3.11 -B tools/replay.py cycle7-emergence
python3.11 -B tests/test_order.py
```

The first command creates a fresh directory and requires all five output files to match exactly. The [order guide](order.md) covers the seed, file inventory and optional output retention. The tests include JavaScript parity when Node is available.

## Check a browser receipt

Save a run from the [local demo](../soul-demo.html). Substitute its file name below. The browser format has a [separate verifier](browser-verifier.md).

```sh
python3.11 -B tools/verify_browser.py FILE
```

## Rebuild the lab from a local copy

With the current sources, keep the folder name you have. The builder checks the four registered Research inputs inside that copy. In the original v0.1.0 kit, keep its supplied folder name `soul-research`. See the [checkout correction](corrections.md#local-lab-rebuild).

To compare the rebuilt page with the bundled one, use a new filename. This step needs only Python 3.11+ and the included files. A successful `cmp` prints nothing and exits with status zero.

~~~sh
python3.11 -B tools/build_demo.py --out rebuilt.html
cmp rebuilt.html soul-demo.html
~~~

If a registered input differs, check the named file against the same revision. Keep your edits separate. The lab needs the exact path-remapped Wasm module from the matching release. The initial native study inventory retained the pre-remapping module digest. Only the native executable was used to measure those panels. The bundled copy is in `artifacts`. The Node 24 integration test exercises both directions, both budgets and five conditions. Use new output filenames.

```sh
SOUL_WASM=artifacts/soul_wasm.wasm node tests/live.mjs browser-check.json
python3.11 -B tools/verify_browser.py browser-check.json
```

## Match the distribution Engine against the entire recorded test

Run `python3.11 -B tools/replay_wasm.py` with Node 24 available. The Python driver regenerates each history. It sends only complete source panels and recorded target observations to a Node adapter. Separate copies of the bundled Wasm recompute 509,952 row statuses, all profiles and all ranks for 296 primary and challenge trials plus 256 secondary trials. A mismatch fails the replay. These are repetitions, never new observations. Regrade the source data independently using the first command above.

Rebuild the module with `python3 -B tools/build_wasm.py` in the matching Engine package under Rust 1.97.1 with the `wasm32-unknown-unknown` target installed. The bundled module digest is `eb4e064bab53b4ad26c4e6d415eb7379393f8d7ac9f288d71c84e4b328a027b7`. Compare those bytes to `artifacts/soul_wasm.wasm` before rebuilding the lab. A separate compile with different tools or options requires its own qualification. The [notices](../THIRD_PARTY_NOTICES.md) identify the reviewed runtime inputs.

## Repeat native execution with the original inventory

The [primary freeze](../studies/transfer/freeze-01/freeze.json) identifies the matching sibling Engine sources and exact release binaries. A different compilation can produce different binary hashes. These commands require that inventory, the Rust toolchain and a fresh output name under `studies/transfer`. The recorded `replay-01` directory is occupied. Use a disposable copy for new results.

```sh
python3.11 -B tools/panel.py replay local-repeat --from-file studies/transfer/formal-01/receipt.json
python3.11 -B studies/budget/study.py verify
```

The primary rerun compares native worker transcripts and predictions. The original secondary verifier checks the local inventory before grading saved predictions. It does not rerun native workers. On an inventory mismatch keep the discrepancy and use the Research-only grade check for its narrower purpose. See the [primary protocol](../studies/transfer/protocol.md), [saved replay](../studies/transfer/replay-01/summary.json) and [secondary protocol](../studies/budget/protocol.md).

## Audit of the original assignment

The first two comparisons scheduled opposite families. Under that promise 29 measurements from a single recipient panel sufficed to reproduce the imported forecast using the same target observations. At 32 observations, a conventional pair-first rule tied 95 whole solves with 576 wrong predictions. The [full audit](../studies/learning/FINDINGS.md) separates this reanalysis from a later 256-history study. That study records 81 matched successes and 642 wrong answers on switched targets. [Inspect all outcomes](../studies/learning/explore.html) or run `python3.11 -B tools/check_learning.py` at the Research root. Neither comparison changes the original denominator.

## Read the Cycle 12 record

Open [the cost explorer](../payback.html#cycle12) or [the four application questions](../retrieval.html) directly. Compare [the displayed series](../data/costs.json) with the [recorded method summaries](../data/timings.json). Filenames and digests in [the evidence registry](../catalog/cycle12.json) identify each upstream report and source. The explorers display archived observations. No runtime timing or model request takes place.

## Check the recorded Cycle 14 totals

Open [the two proof cohorts](../payback.html#proofs) offline. From the Research root, run this Python 3 example to recompute the totals from the ordinary runs in [the timing file](../data/proofs.json). It checks the arithmetic behind the chart without running a new benchmark. Each row contains full process CPU, earlier tasks, later tasks and the remaining overhead in nanoseconds.

~~~python
import json
from pathlib import Path
from statistics import median

groups = json.loads(Path("data/proofs.json").read_text())["panels"]
assert sum(group["outcomes"] for group in groups) == 61_792
for group in groups:
    for method, totals in group["totals"].items():
        records = [h["methods"][method]["runs"] for h in group["histories"]]
        assert all(r[0] == sum(r[1:]) for runs in records for r in runs)
        cpu = sum(median(r[0] for r in runs) for runs in records)
        assert cpu == totals[0]
    if group["panel"] != "equal":
        direct = group["totals"]["direct"][0]
        paired = group["totals"]["eager-paired"][0]
        print(group["panel"], f"{100 * (1 - paired / direct):.2f}% less CPU")
~~~

Expect 31.37% and 31.84% for the matched comparison. The equal-size extension has a different method set and a loss against direct verification. The [capability matrix](CAPABILITIES.md#cycle-14) explains the controls and repeated outcome count. The [source registry](../data/cycle14-sources.json) records each underlying revision and digest.
