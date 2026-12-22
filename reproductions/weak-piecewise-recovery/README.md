# Recovering and compiling the WEAK contact regions

The published WEAK first contact refutes a single global degree-six polynomial. Its signed response is instead continuous and piecewise affine. This study recovers the entire response on the admissible quarter grid, including the gaps left by a sampled-interval fit. The fitted slopes, offsets and junctions come from ordinary portable Context receipts. The prior drive-minus-resident projection, odd symmetry, continuity, four-piece cap and exact integer grid are supplied. Verification treats those assumptions as explicit constraints.

## Eleven-observation certificate

For each of four ordered regions, choose two anchors. Between the second anchor of one region and the first anchor of the next, choose one more observation. Require each of these three ordered triples to be noncollinear. Each such triple forces a kink strictly inside its open span. The spans are disjoint. A continuous response with at most four affine pieces therefore has exactly one kink per span and none between the two anchors in each region.

The anchor pairs determine four affine forms. Continuity forces each kink to be at the intersection of the neighboring forms. The verifier checks that these intersections are in their compelled spans and reproduce the third observation. The first and last inferred line extend to the declared domain endpoints. For the signed portable response the three inferred magnitude thresholds are 4Q/3, 12Q/7 and 2Q, where Q = 2^37. The inferred slopes are 3/4, −3/4, 1 and 0. An independent rational verifier recomputes the complete certificate from the observed witness coordinates in the receipt.

Passive candidate generation sorted folded observations and gathered exact collinear runs, using 32, 128 and 64 actual Context pushes on three fixed source seeds. The 11 witnesses certify only the response shape. The nonlinear flags were recovered independently by enumerating the 16 binary tables over four regions and matching aggregate first-plus-second event counts. All three fits have the unique table (0,1,1,1). This assumes the event flag is constant within a physical region. The compiler refuses an on-grid flag discontinuity without a boundary convention. The on-grid crossing at 2Q has the same flag on both sides.

Separate endpoint checks against the published contact law establish response and flag equality on all 274,877,906,945 signed quarter-grid points in [−4Q,4Q]. This is a mathematical domain count. Keeping only the observed interval spans of the same fitted lines covers 179–222 billion points. Valid Context channels stay within [−2Q,2Q] per resident, and both slips remain within [−4Q,4Q]. For the portable workload, both contact inputs satisfy the quarter grid. The implementation uses a signed 64-bit motion path and a 128-bit energy ledger with one terminal determination of heat.

## Executable procedure and comparison

Let L0 through L3 denote the acquired affine lines on magnitude x. For the recovered alternating sequence of slopes, the exact joined function is

    L0(x) + min(L1(x) − L0(x), 0)
          + max(L2(x) − L1(x), 0)
          + min(L3(x) − L2(x), 0).

Only earlier hinges contribute before each new junction. The adjacent differences telescope to the applicable line. A compiler can recover that form, including a one-cut nonlinear flag, from the certified representation. The procedure needs neither a sampled answer cache nor a branch per physical region. The conventional fixed-constant hinge uses the same procedure with coefficients available at compile time. The published standalone direct control evaluates the documented branch equations inside the identical terminal ledger.

Every acquired interval and hinge model, the fixed hinge and the direct control matched the released runtime on all eight observable fields across 278,528 exact prefix receipts per method, including zero-length prefixes and two fixed held panels of 8,192 full sixteen-pulse channels each. All checked methods refused invalid pulses and overlength packets where those interfaces were exercised. The same held qualifications ran with the development native runtime. Both runtimes produce identical certificate witnesses, coefficients and held outcome counts. We timed four arms in rotated order across 20 pairs per panel on one Apple silicon Mac using Rust 1.97 and optimization level 3. The cold accounting charges passive source execution, sorting, attempted fit, branch certificate and operator compilation once. Generation of held test inputs and independent experimental grading were outside the timed interval.

| Direct comparison | Test workload | Acquired hinge cold | Acquired hinge warm | Conventional fixed hinge |
| --- | --- | ---: | ---: | ---: |
| Desktop development terminal | Two wide sixteen-pulse panels | 5.20–6.51% faster | 7.59–8.79% faster | 15.19–16.18% faster |
| Standalone conventional terminal | Same two wide panels | 8.98–9.39% slower | 6.36–6.64% slower | 1.97–3.49% faster |
| Desktop development terminal | Narrow generated scheduler shapes | 19.04% slower | 13.97% slower | 4.20% slower |
| Standalone conventional terminal | Same narrow shapes | 7.80% slower | 3.34% slower | 4.36% faster |
| Desktop development terminal | 32 authorized historical Workbench channels, 35 pulses | 4.40% slower | 10.76% faster | 19.56% faster |

The historical Workbench values are aggregate arithmetic-loop timings. A timing sample repeats the same 32 short channels 512 times. All exact receipts agree. This panel has no direct standalone timing and does not establish whole-application latency or quality. The stronger conventional terminal and fixed hinge retain the overall performance lead. The benefit isolated here is recovering a previously unspecified executable representation and certifying it within an explicit class.

A fresh build from the exact published source archive independently reproduced the certificate and all held outputs. On the two wide panels the acquired hinge was again slower than the standalone conventional terminal by 5.68–6.83% warm. The fixed hinge was 1.12–3.29% faster in that repeat. [Repeat timings](released-repeat-timings.json)

## Revision and failure boundary

For each of the three acquired witness sets, the rational checker exposes 64 same-family scale shifts spanning 96/128 through 160/128 of the original scale, excluding 128/128. In every shift the old witness values expose stale reuse. The unchanged witness locations support full shape refitting in 5, 2 and 6 of those shifts, respectively. The other 59, 62 and 58 cases require further observations or exact direct evaluation. Model compilation and qualification for the nonlinear event flag are separate from these shape-only revision checks.

A continuous triangular perturbation within an unused interval preserves every selected witness and remains in the transfer hull. It changes a quarter-grid point while adding new kinks. It is an explicit limit on validation with the same witnesses when the assumed four-piece cap fails. A changed law must re-establish its current scope. These runs do not alter the Desktop runtime or use an acquired contact law for model routing.

## Offline replay

With Rust stable and Python 3.11, work in an empty directory containing this study and the published SOULDEX Desktop 0.73.0 source. The public receipt was replayed from a fresh sibling directory using only the already published vendored runtime. No install, account, model or network is needed after obtaining that source package. [Desktop source and verification files](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
tar -xzf /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz souldex/vendor/soul-runtime
rustc --edition 2021 --crate-type rlib --crate-name soul_runtime -C opt-level=3 \
  souldex/vendor/soul-runtime/src/lib.rs -o libsoul_runtime.rlib
rustc --edition 2021 -C opt-level=3 --extern soul_runtime=libsoul_runtime.rlib \
  replay.rs -o replay
./replay > local.csv
python3.11 -B verify.py held-current.csv local.csv > local-grade.json
python3.11 -B verify.py local.csv > local-timings.json
```

The verifier compares the exact acquisition witnesses and held counts, recomputes the conditionally sufficient eleven-observation certificate, grades the public branch boundaries and runs the independent revision and above-cap controls. Timing varies by machine and run. The two saved CSVs retain generated panels with separate direct baselines. `results.json` summarizes the Desktop development comparator and `released-timings.json` summarizes the standalone comparator.
