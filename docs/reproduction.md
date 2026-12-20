# Reproduce a result

Work from the Research root. Use Python 3.11 or later on Unix for the panel tools. The native studies used CPython 3.14.6 on arm64 macOS. Preserve recorded files, original line endings and Python assertions. The checks use the standard library.

**Studies through Cycle 18** · [Cycle 15](../cycle-15.html) · [Cycle 16](../cycle-16.html) · [Cycle 17](../cycle-17.html) · [Cycle 18](../cycle-18.html) · [Earlier studies](earlier.md) · [Website editions](site-record.md)

## Inspect the later research record

Run `python3.11 -B tools/check_catalog.py` from this Research checkout. It verifies the original ledger separately, then checks the later extracts, counts, control ratios and links to each study. The JSON fields give CPU in milliseconds unless the factor diagnostic explicitly says microseconds. Its arrays are ordered target only, then with source. The cost table reports one median per panel. No arithmetic on summaries reruns the original studies.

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

For a source build, keep the directory name `soul-research` and supply the exact path-remapped Wasm module from the matching release. The initial native study inventory retained the pre-remapping module digest. Only the native executable was used to measure those panels. The bundled copy is in `artifacts`. The Node integration test exercises both directions, both budgets and five conditions. Use new output filenames.

```sh
python3.11 -B tools/build_demo.py --wasm artifacts/soul_wasm.wasm --out rebuilt.html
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
