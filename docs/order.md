# Does the order of the symbols matter?

Open **Order study** in the local demo. The first world has seven columns and five rows. Each of the seven original outlets agrees with a calculation made from the row histories. Choose **Shuffle columns**. Only two still agree, even though each column contains exactly the same symbols as before.

1. Select column 2. In the original order its outlet is 2. The recorded shuffle gives 1. Check the counts for each symbol and follow the moving carrier down the column.
2. Select **C6** and shuffle again. All seven outlets agree. C6 adds modulo six. Changing the order of a sum leaves it unchanged. S3 composes permutations, where exchanging two neighbors can change the result.
3. Return to **S3** and **Reset order**. In column 1, use **Probe column** and **Probe again**. The first two emissions are 1 and 0. Five reads leave this column full of zeros. Undo each read with its saved emission to recover the original column.
4. Use **Swap** to make a custom arrangement, or select another recorded world. A swap changes the selected pre-probe arrangement and clears reads. **Reset order** restores the acquired field. The counts at the top always compare untouched copies. The board previews the next probe on the current copy.
5. Open **Follow the incoming symbols**. Play the path, step through one cell at a time or move the slider. Readers who prefer reduced motion have the manual controls. Each incoming symbol crosses its row from left to right.

The selected rule and world determine the original field, inputs and shuffle. Switching either starts a fresh interactive copy. Custom trials stay separate from the archive.

## What the test measures

At every contact, the cell keeps the incoming symbol and the carrier leaves with the product of the incoming symbol and the old resident. The same contact moves a row input east or a neutral probe south. A read changes any column that contains a nonzero symbol. Saving the outlet lets us run the contacts backward.

The [scalar calculation](../research/cycle7_emergence/oracle.py) starts with an empty prefix for each history. For each new input, start the next prefix with that input. Multiply it by each element of the old prefix in order, appending each running product. After all inputs, multiply the resulting values down each column starting at zero. This gives a target for each original column without access to the initial field or stored answers.

In the [browser implementation](../demo/order.js), the material uses a product table. The separate calculation composes the three images of a permutation directly or adds modulo six. The browser computes all predictions before opening its recorded answer block. It checks every trial field and shows the live and recorded values separately. The compact data retains the archive order. The browser comparison cannot authenticate a modified page. The Python replay below is the independent check against the pinned study files.

| Recorded cohort | Rule | Unexposed | Original | Shuffled |
| --- | --- | ---: | ---: | ---: |
| Both fresh shapes | S3 | 275/1,536 | 1,536/1,536 | 603/1,536 |
| Both fresh shapes | C6 | 227/1,536 | 1,536/1,536 | 1,536/1,536 |
| Exhaustive 2 × 2 | S3 | 432/2,592 | 2,592/2,592 | 1,296/2,592 |
| Exhaustive 2 × 2 | C6 | 432/2,592 | 2,592/2,592 | 2,592/2,592 |

These are outlet counts. Across the **256 fresh worlds**, 255 lost at least one correct S3 outlet after shuffling. A second read of the selected column changed the S3 outlet in 215 worlds and the C6 outlet in 202. For the fresh S3 inputs and a first probe of every column, the direct calculation used 31,360 group multiplications against 62,720 modeled contacts. The [report](../research/cycle7_emergence/report.md) separates this workload from verification overhead. These counts establish no speed or energy advantage. The experimenter supplies the algebra, placement, inputs and questions. This is a bounded history experiment, separate from the Engine transfer benchmark.

## Replay from a clean directory

Run from the Research root with Python 3, the standard library and assertions enabled. The command creates the working directory. Leave the archived study in place.

```sh
python3 -B tools/replay.py cycle7-emergence
```

To inspect the generated files, give an existing parent directory outside the archive. Each invocation creates a new child there. Without this option the temporary directory is discarded.

```sh
python3 -B tools/replay.py cycle7-emergence --keep-in .
```

The [replay tool](../tools/replay.py) pins the SHA-256 of all 13 archived files. It checks the file inventory and copies only `law.py`, `oracle.py`, `study.py`, `protocol.md`, `freeze.json`, `audit.py` and `account.py` into the fresh directory. It runs three stages with assertions enabled and bytecode writes disabled.

1. [Generate](../research/cycle7_emergence/study.py) all worlds from the recorded seed `90559fb45ba5a6f3b86722ed43d09b30`. The study checks its original [four-file freeze](../research/cycle7_emergence/freeze.json).
2. [Audit](../research/cycle7_emergence/audit.py) the new records without importing the medium, oracle or study. The [expected counters](../research/cycle7_emergence/audit.json) include 368,005 scalar contacts, 128,256 inverse checks during acquisition, 33,024 probe outputs and 8,256 repeat outputs.
3. [Count operations](../research/cycle7_emergence/account.py) by replaying both rules on each generated world. Compare every trial field, including the controls, and require exact byte equality for `results.jsonl`, `summary.json`, `seed.json`, `audit.json` and `account.json`.

A passing run reports **3,104 law/world trials in 1,552 worlds**. Missing or extra files, edited source, changed outputs, disabled assertions and failed child processes stop the replay. The comparison includes line endings and the order of serialized fields. Preserve LF bytes. A runtime that produces different output cannot claim an exact replay. Never replace the pinned results to resolve a disagreement.

## Provenance and checks

The full [Cycle 7 directory](../research/cycle7_emergence/) was extracted without edits using `git archive c387d534f4f0a83b62f300e61a58a102a7e85a09 research/cycle7_emergence` from the historical `soul-engine` repository. The original [protocol](../research/cycle7_emergence/protocol.md), [seed](../research/cycle7_emergence/seed.json), [summary](../research/cycle7_emergence/summary.json) and [accounting](../research/cycle7_emergence/account.json) remain beside the source. The replay tool, browser and tests are later additions outside that directory.

[results.jsonl](../research/cycle7_emergence/results.jsonl) contains 1,076,787 bytes. Its SHA-256 is `94174b8c9862a146a31084184338c3350b0a03a9887d9a4074a97f2e90fe3bf9`. Lines 1–1,296 cover every four-symbol history at 2 × 2 with fixed initial material. Lines 1,297–1,424 hold the fresh 7 × 5 worlds, and lines 1,425–1,552 hold the fresh 5 × 7 worlds. Both laws receive the same world on each line.

Run the [checks](../tests/test_order.py) from the Research root. Node is optional for Python replay and required for the browser calculation test. No package installation is needed.

```sh
python3 -B tests/test_order.py
```

To rebuild the two embedded data blocks from the pinned evidence after editing the demo source, run `python3 -B tests/test_order.py --refresh-demo` before rebuilding the combined demo. The input block stores dimensions, initial symbols, ordered histories, updates, probe column and source row indices. The evidence block stores the eleven original trial fields in file order, S3 then C6 for each world.
