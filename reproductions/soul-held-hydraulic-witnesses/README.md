# Exact witnesses on held hydraulic-rig observations

A fixed and two early-stopping readers agreed with the independently computed
complete-row pressure target on all 166 admitted cycles from 192 frozen held
rows. There were 121 positive and 45 negative decisions. The remaining 26 rows
had provider flag 1 and all exact readers refused. The no-acquisition arm
refused all 192. Early stopping used 662 logical block reads versus 1,992
for full fixed scans, a 66.8% reduction. The calibration-ranked order was
identical to chronological order. Ranked stopping saved zero additional
blocks and added 528 calibration comparisons.

The target asks whether any recorded PS1 token reaches the threshold. The
lower median of maxima from 44 provider-admitted calibration cycles was
189.98 bar. A positive block supplies a witness about recorded samples.
The result applies to the digitized acquisition at its recorded row boundary.
The receiver uses the source digest, profile flag and row address for an
immutable operational epoch. Its malformed and stale response controls are
injected into that receiver contract. Continuous pressure, real-world
stability between samples and decision authority over valve condition would
need their own calibrated physical evidence.

## Held cohorts

| Original rows | Admitted | Positive | Fixed full blocks | Chronological or ranked blocks |
| --- | ---: | ---: | ---: | ---: |
| 641–704 | 62 | 17 | 744 | 558 |
| 1281–1344 | 52 | 52 | 624 | 52 |
| 1921–1984 | 52 | 52 | 624 | 52 |
| Total | 166 | 121 | 1,992 | 662 |

The block selection modes used the same twelve-block budget and target. The
difference reflects conventional early stopping. The later two held strata
contain only positives among admitted rows, so the aggregate depends on the
fixed mix of cohorts in one rig.

## Controls and costs

- All 664 injected guard violations refused. Wrong-channel, missing-response
  and changed-incarnation controls were built from otherwise decisive
  observations. The ungated stale policy accepted 121 positive foreign
  witnesses, six of which were false for the receiving row. This checks
  replay-bound epoch and scope enforcement, with deliberate receipt faults.
- The artificial common-support binary channel refused all 332 outcome
  branches. The valve-class exact policy refused all 166 admitted rows because
  it had no certified PS1-to-valve mapping. The full-row reference used the
  original provider valve label for this control. These counts do not
  characterize the physical noise distribution.
- The custodian decompressed 91,391,892 bytes for PS1 and 31,196 bytes for the
  profile. It parsed 2,688,000 registered original sample tokens and materialized
  the observations before the readers ran. On the test machine preparation
  took 1.878 s, including 1.266 s for the independent exact-rational reference,
  and reached 25,411,584 bytes peak resident memory.
- The exact reader used a 130,871-byte prepared observation file. In one
  network-denied replay, fixed, chronological and ranked arms took 1.490,
  0.568 and 0.575 ms, including approximately 0.806, 0.290 and 0.298 ms
  of verifier work respectively. Process peak RSS was 23,756,800 bytes.
  The rank fit took approximately 0.035 ms and retained a 27-byte canonical
  JSON ordering in addition to the common eight-byte threshold representation.
  These are local replay measurements after materialization. The 500 original
  tokens represented by each block read are a logical accounting unit.
  Sensor I/O, wall time for a non-materialized reader, and energy were unmeasured.

## Custody and replay

The [protocol](PROTOCOL.md) was committed with a DCO sign-off before
acquisition. The [opaque source receipt](SOURCE.json) was committed with a
DCO sign-off before any archive members were opened. A separate custodian derived and retained the complete-row grade.
No reference was passed to the reader. Two independent preparations of the
pinned source matched reference bytes and deterministic observation rows after
excluding process timings. Two network-denied executions of the frozen
scorer produced the same transcript. The independent verifier used exact
rationals to grade the full original rows and compare each arm's access order.
The custodian's [aggregate receipt](RESULTS.json) omits raw sample values and
per-cycle references. [Research #85](https://github.com/yochaiak/soul-research/issues/85)

Fetch the original archive at the URL in [SOURCE.json](SOURCE.json). With
Python 3.11 or newer, run the following from this directory. Use a fresh
scratch directory for each run. For a held evaluation, have a separate operator
perform preparation and grading. Give the reader only the observation file and
its digest. Record the transcript digest before grading.

```sh
scratch=$(mktemp -d)
archive=/path/to/downloaded/uci-447.zip
source_digest=$(python3 -IBS -c 'import json; print(json.load(open("SOURCE.json"))["sha256"])')
python3 -IBS prepare.py "$archive" "$source_digest" "$scratch/provider.json" "$scratch/reference.json"
provider_digest=$(shasum -a 256 "$scratch/provider.json" | cut -d ' ' -f 1)
python3 -IBS read_witnesses.py "$scratch/provider.json" "$scratch/transcript.json" \
  --manifest SOURCE.json --provider-sha256 "$provider_digest" --metrics "$scratch/metrics.json"
transcript_digest=$(shasum -a 256 "$scratch/transcript.json" | cut -d ' ' -f 1)
python3 -IBS verify.py "$scratch/provider.json" "$scratch/reference.json" \
  "$scratch/transcript.json" "$transcript_digest" | diff -u RESULTS.json -
```

The data are by Nikolai Helwig, Eliseo Pignanelli and Andreas Schütze,
*Condition monitoring of hydraulic systems*, UCI Machine Learning Repository,
CC BY 4.0. [Dataset and license](https://doi.org/10.24432/C5CW21) ·
[Experimental methodology](https://doi.org/10.1109/I2MTC.2015.7151267)
