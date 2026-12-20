# A four-byte lesson, decoded

Open [the lab](../soul-demo.html). Leave A as the donor and use 64 observations. Read the bytes from left to right. Write down what you expect B to lose if the record is removed.

| Byte | Example | Meaning |
| --- | --- | --- |
| 1 | 01 | Profile format |
| 2 | 07 | Seven switches, or 128 settings |
| 3 | 09 | Nine complete source panels |
| 4 | 06 | The bits for individual and pair effects are set |

The last byte can be 0a for individual and triple effects. The constant is always allowed. Imagine a switch that toggles a light by itself and a second rule that toggles it when two switches are on together. If both rules fire, the two flips cancel. A keeps the sizes of the groups. B still needs observations to work out which switches are involved.

## Ask a question the receipt can answer

1. Commit the lesson and generate the target. Leave the right answers sealed while you inspect which settings were observed.
2. Reveal and compare the learner against its original self and the conventional solver. If they tie, count the number of wrong and withheld answers separately.
3. Remove the lesson. The observations stay fixed. Does the verdict change? Save the receipt and check it with [the independent reader](browser-verifier.md).
4. Open [the recorded follow-up](../studies/learning/explore.html). Select trial 131 and compare three lessons with nine. Pairs first appear in lesson eight. Choose Switched to see 48 correct and 48 wrong answers. Read the [full denominator](../studies/learning/FINDINGS.md) before interpreting this example.

## Read a result without a browser

From the Research root, use a Python 3.11+ interpreter.

```sh
python3.11 -B examples/read_trial.py 131
python3.11 -B tools/check_learning.py
```

The first command displays one recorded case. The second independently rechecks every case. Neither starts a new experiment.
