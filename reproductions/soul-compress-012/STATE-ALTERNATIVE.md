# COMPRESS-012 finite predictive-state alternative

Proposed here before any scoring, and later scored in the [synthetic](SYNTHETIC-REPORT.md) and [development](DEVELOPMENT-REPORT.md) phases. Freeze a synthetic protocol before fitting it, then freeze a separate external development test. Held-out and different-site samples remain closed. [Research #78](https://github.com/yochaiak/soul-research/issues/78)

## What the published refusals identify

I independently reconciled the two published evaluation receipts. Each of four windows contributes 512 attempts per arm. January, April and October each recorded 512 inconsistent anchors. July recorded 511 inconsistent anchors and one eligible model for which the complete-byte selector chose a fixed mode. Engine and direct arithmetic agree on proposal and selected archive digests, with zero acquired selections and 48,153 complete bytes each. The two family denominators are 1,024 each from the published schedule. The recorded fit fields are `fit_attempts`, `acquired_proposal_outcomes` and `proposal_sha256`, so neither the family nor the anchor of the eligible fit can be recovered from those aggregates. [Primary receipt](../soul-compress-002/held-out/receipts/primary/evaluation.json) · [Replay receipt](../soul-compress-002/held-out/receipts/replay/evaluation.json)

The test required four consecutive observations at each registered anchor to satisfy exact finite-difference equations before the proposal could enter residual coding. With consecutive second differences `b0` and `b1`, the affine gate requires both to vanish and the quadratic gate requires `b0 = b1`. The 2,047 refusals occurred at admission. The one eligible case reached complete-byte selection, where a fixed mode was chosen. Its cost margin and any tie remain unspecified. The relative effects of the family, witness positions, strict fit and alternative residual costs remain unidentified. The new test admits approximate emissions and moves selection to paid residual cost. [Frozen scheduler](../soul-compress-002/paid-residual/src/main.rs) · [Matched arithmetic](../soul-compress-002/paid-residual/src/model.rs)

## Learn a quotient of difference histories

Let `g[t] = sign(x[t] − x[t−1])` on exactly reconstructed signed i32 samples. Before predicting `x[t]`, the observable history `h = (g[t−2], g[t−1])` is one of nine pairs over `−, 0, +`. Learn a partition `q(h)` with at most six classes. Admit a partition only if `q(a,b) = q(c,d)` implies `q(b,z) = q(d,z)` for every `z` in the alphabet. This right congruence makes the next state `T(q(a,b), z) = q(b,z)` well defined even for transitions absent from training. The learner supplies the partition and a lower-median training increment `μ[s]` per state, with at least eight training predictions in each class. The transition table follows from the partition. The human-supplied grammar fixes the sign feature, two-symbol history, maximum class count, congruence, estimator, support rule, residual transform and code. This finite partition tests paid predictive equivalence within the grammar. Causal-state reconstruction studies a broader equivalence over conditional future distributions. [Shalizi, Shalizi and Crutchfield](https://arxiv.org/abs/cs/0210025)

For the current state `s`, predict `p = clip_i32(x[t−1] + μ[s])` and code the exact signed residual `r = x[t] − p`. Compute all differences, sums before clipping and reconstruction in i64. The maximum absolute increment or residual is `2^32 − 1`, so canonical ZigZag ULEB128 takes at most five bytes. Start the suffix with the final exact prefix sample and the paid initial state computed from that prefix, seeding pre-stream history and sample with zeros. Given equal previous sample and state, the decoder computes the same `p`, restores `p + r` with an i32 range check, and computes `g[t]` and `T(s, g[t])` from the exact restored sample. Induction gives exact reconstruction and equal states. The decoder needs the transition table and state increments from the archive. Training and the partition-search trace remain encoder work.

## Complete comparison

Use a 25-byte common envelope with four-byte versioned magic, u32 total and prefix counts, one mode byte, two u32 body lengths and a u32 CRC over restored little-endian i32 bytes. A state mode pays one byte each for class count and initial state, `ceil(3K × bit_length(K−1)/8)` bytes for the ordered transition table including zero padding, and every state increment as a signed canonical ZigZag ULEB128. Use the same frozen Zstandard settings for the fixed first-difference prefix and suffix residual frames. Charge frame metadata, any dictionaries and any deployment cost for separately shared models. Reject unknown modes, out-of-range states, excess padding, noncanonical integers, truncation, extra bytes and decompressed residual streams exceeding five bytes per sample. A standalone seekable extension would also pay the predecessor and state at every admitted restart.

Fit on the first 1,024 samples of each proposed 4,096-sample synthetic member. Rank by the model bytes plus the measured byte cost of coding the training residuals, with ties resolved by class count and canonical partition order. Serialize the prefix with the fixed prefix codec, apply the selected model unchanged to the suffix, and score the complete verified file. Compare a fixed delta model with acquisition removed, a single learned increment, the last-sign context, the full nine-history table, and the direct conventional learner over the identical quotient grammar. Compare full-stream delta plus Zstandard and qualified Sprintz Delta with their native and integrity-normalized counts. Charge prefix preprocessing, fits, rejected candidates, archive selection and independent verification to both learners. A proposed limited-budget comparison allows each method 16 or 64 distinct shortlisted partitions, including support refusals, with one conventional training-only ordering fixed before scoring. The complete grammar of 152 partitions remains the conventional reference. Cap each arm at 30 seconds and 64 MiB peak RSS. Keep failures and ties in the denominator.

Use a planted three-state control where states distinguish a nonpositive last increment, the first positive increment following a nonpositive one, and two consecutive positive increments. The last two states share the most recent sign but predict different next increments. Set their central increments to `1200, 2400, −1800` in state order, add bounded integer jitter and predeclare rare sign overrides and zero increments to exercise all histories. Pair with a seeded within-segment permutation of the increments as a marginal-matched null. Freeze seeds, exploration rates and minimum coverage before scoring. The learner sees only samples. Check recovery of the planted partition up to state renaming, support in prefix and suffix, exact replay, negative outcomes on the null, and whether residual savings pay for the complete wire. An Engine proposer must earn either better paid bytes than the matched limited-budget learner on the untouched suffix or equal bytes at lower measured total acquisition and verification cost. An exhaustive direct tie establishes conventional representational parity.

## Structural count

The enumeration below consumes no observations. The Bell partition total is 21,147. The congruence counts for one through six classes are 1, 3, 22, 39, 42 and 45, totaling 152.

```python
from collections import Counter
from itertools import combinations

def partitions(prefix=(0,), classes=1):
    if len(prefix) == 9:
        yield prefix, classes
        return
    for label in range(classes + 1):
        yield from partitions((*prefix, label), max(classes, label + 1))

counts = Counter()
partitions_seen = 0
for q, classes in partitions():
    partitions_seen += 1
    if all(q[i] != q[j] or all(q[3 * (i % 3) + z] == q[3 * (j % 3) + z]
                               for z in range(3)) for i, j in combinations(range(9), 2)):
        counts[classes] += 1
assert partitions_seen == 21_147
assert [counts[k] for k in range(1, 7)] == [1, 3, 22, 39, 42, 45]
```
