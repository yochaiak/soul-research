# Held hydraulic observation protocol

## Source and custody

Use the UCI release of Nikolai Helwig, Eliseo Pignanelli and Andreas Schütze's
*Condition monitoring of hydraulic systems*, DOI 10.24432/C5CW21, CC BY 4.0.
The archive contains 2,205 measured 60-second cycles of the ZeMA hydraulic rig.
Use only PS1 (pressure, 100 Hz), the cycle alignment, and the provider's stability
flag from the last profile column for admission. The independent custodian holds
the native archive, reads the complete row reference independently, and withholds
reference outputs and the valve label from the reader until its transcript is
frozen. Freeze the retrieval URL, opaque archive bytes and SHA-256 before
opening archive members. Preserve raw input in custody and publish the pinned
replay procedure and aggregate receipts. [UCI dataset](https://doi.org/10.24432/C5CW21) ·
[Experimental methods](https://doi.org/10.1109/I2MTC.2015.7151267)

One-based calibration rows are 1 through 256. One-based held rows are 641
through 704, 1281 through 1344, and 1921 through 1984 inclusive. Membership and
ordering may not change after inspection. Require 2,205 rows in both source
files, 6,000 finite decimal PS1 tokens in each selected row and five integer
profile fields. Profile flag 0 admits a cycle. Flag 1 gives a scoped refusal.
Report denominators and class counts per block. The physical rig recorded the
stability annotation. The test checks archive alignment and authority binding
operationally. It does not independently remeasure physical stability.

## Target and test

The exact target is whether the maximum recorded PS1 value in the entire row
is at least the lower median maximum among the admitted calibration rows.
Compare original decimal tokens exactly. Registration of this cycle-level
target intentionally makes a block maximum a sufficient witness of a positive
answer. The witness concerns recorded pressure. It supplies no assertion about
true continuous pressure between samples or sensor calibration error. An exact
negative requires all twelve blocks. Split each cycle into twelve consecutive
blocks of 500 tokens, numbered 0 through 11. Each paid block read returns its
exact maximum. Freeze the threshold through calibration only. Global learned
order ranks blocks by the number of admitted calibration cycles in which each
block's maximum reaches threshold, breaking ties by increasing block index.

Use the same threshold, admission gate, authorized block set and twelve-read
cap for fixed full scan, chronological early stopping, and early stopping with
the learned fixed order. Both stopping policies authorize the first positive
witness and otherwise inspect every block. The no-acquisition reader always
abstains. The empirical comparisons are learned-order versus chronological
early stopping and each versus the fixed full scan. The registered hypothesis
is that one or both early-stopping readers can reduce paid held block accesses
while preserving all fixed full-scan decisions. Any savings from the trained
ordering must also be compared with its extra planning costs. The learned
ordering is fixed before holdout. Selection of later readouts does not depend
on intermediate values except for the decision to stop.

Every response binds the source digest, cycle, readout scope and archive
incarnation to the admitted epoch. Verify scope and epoch before accepting a
witness and again before committing an answer. For each admitted held row,
rotate the admitted sequence by one and offer the prior row's first
threshold-reaching block in chronological order if available, or block zero
otherwise. The epoch-checked reader must refuse. Count separately how often a
positive-only unaudited reader would falsely accept. Exercise wrong channel,
missing response and changed incarnation with unchanged value as additional
adverse controls. These controls inject stale or malformed receipts into a
replay. They do not alter the historical instrument observations.

For the shared-support control, mask the first chronological block's threshold
bit with an unobserved independent Bernoulli flip of probability 1/4. Enumerate
both outcomes per admitted row to check positive probability for each state.
The generic exact decision under this readout model abstains. Since the model
also requires target classes to coexist for nontrivial ambiguity, report the
observed class counts and the assumption that the declared state family
includes both values. No claim about absolute continuity of the real analogue
sensor follows from this engineered control.

A separate reference check uses the provider's valve annotation (100 vs
90/80/73) as a physical classification target and tests the exact policy's
refusal. No deterministic calibration contract linking PS1 to valve condition
is provided. This check cannot infer that real sensor distributions fully
overlap. Report reference class counts and withheld authorizations.

## Ledger and stopping rules

Report preparation bytes and elapsed time for the custodian, reference work,
available calibration rows and values, incremental training visits to retained
calibration maxima, retained ordering size, block calls, equivalent raw tokens,
runtime on the replay host, and memory measurements with limits stated. A
logical read is 500 raw tokens at the receiver. The replay uses materialized
maxima. Instrument acquisition, I/O latency and energy require separate
measurement. Independent grading uses the complete PS1 row rather than the
partial response or a claimed target from a policy. A missing frozen member,
misalignment, changed source hash, mismatched references, or any incorrect
exact authorization prevents qualification. Preserve results and negative
cases without replacing rows, thresholds or controls.
