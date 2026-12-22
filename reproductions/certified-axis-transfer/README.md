# Certified template recovery from output slices

The earlier portfolio spent time trying inverse-response coordinates under unrelated or changed regimes. Compiled direct interpolation was cheaper on mixed, drifting and distractor-heavy streams. This experiment asks whether already charged authority observations can expose a useful acquired template before paying for repeated inverse lookup. It isolates mathematical routing and held exact results. The Desktop WEAK physical contact, application adapter and language-model policy receive no change. The deployed WEAK contact already uses a bounded piecewise rule in `crates/soul-runtime/src/lib.rs`, with its fixed-point and conservation bounds in `docs/SOUL-RUNTIME.md`.

## Recovery and validation

Let the acquired response be `F(z)=Az³+Bz²+Cz+D`, strictly increasing on the reals, and restrict a candidate quadratic coordinate to `Q(t)=at²+bt+c`. Observing `F(Q(t))` at the seven existing certificate knots `0,±1,±2,±3` gives exact leading coefficients `r6,r5,r4` by even and odd differences. A quadratic coordinate implies

    r6 = A a³
    r5 = 3 A a² b
    r4 = 3 A a² c + 3 A a b² + B a².

An exact integer cube root and divisions uniquely recover `a,b,c` when `r6≠0`. For an axis of degree one, `r3=A b³` and `r2=(3Ac+B)b²` determine its linear and constant coefficients. A constant axis leaves the constant coordinate to the other axis. The two coordinate shapes determine the rank-one cross coefficient up to sign by `qxy²=4qxxqyy`. The existing `(1,1)` observation selects a valid sign. Compatibility with the supplied rank-one class and the null-direction linear term are checked before verification.

Every accepted predictor matches all 28 observations in the same degree-six unisolvent certificate as the published portfolio. Every refusal reuses those observations in exact full-grid interpolation. The full grid supplies validity under its declared degree and stable scope. Axis signatures only organize work. One family of aliases modifies the output by `xy(x−1)(y−1)`, keeping both slices and `(1,1)` unchanged. It passes the candidate shape check and still fails the independent certificate. A rational-valued coordinate input outside the integer recovery domain has an exact direct fallback.

## Comparisons

The published controls use the same acquired templates, observed responses and held evaluations. A signature-only control uses the same leading-degree check and shortcut output evaluator while retaining inverse lookup for acquisition. A stronger conventional direct control specializes the exact interpolation weights and bivariate Horner evaluator once, with arbitrary query coordinates accepted at runtime. If the held output coordinates repeat, a further direct control composes interpolation and evaluation into one precomputed linear map. That comparator uses the query locations and the shared grid geometry without any held answers. These conventional optimizations are included because a generic interpolation loop would give a weak lower bar for learned arithmetic.

The exact prefetched recovery path evaluates the required authority grid once. It shares those values across candidate screening, verification and fallback. The integer cube-root cache has at most 128 entries, starts empty per workload, and never supplies evidence of validity. The retry gate uses only actual certificate outcomes for the same opaque context. Two failures start a bounded skip interval of 7, then 14 and at most 28 context visits. One certified success resets the interval. An always-refusing context makes at most two attempts per 30 visits after the ramp, and stable recovery can wait up to 28 intervening visits. The matching contextual-frequency probe backoff stays in the comparison.

Acquisition, applicable calibration, generated operator setup, cache maintenance, all authority calculations, failed attempts, output verification and fallback are accounted for in the timed data. The common grid setup is recorded separately. The initial acquisition has 363 source observations and the earlier portfolio calibration uses its measured observations. The experiment includes fixed or varying held query locations on independently generated coherent, stationary, drifting, irrelevant and alias-heavy streams. Same-scope exact results are required for every arm. Times are local software wall times and represent no physical energy measurement or external authority latency.

## Measured boundary

Nine paired repetitions covered 432 tasks per seed, regime and query geometry. The general arms matched all 207,360 held outputs per repeat. The fixed-query direct control matched the 103,680 applicable outputs. Each task used exactly 28 distinct authority observations. Independent checks recovered 240 axis coordinates and refused all 64 aliases constructed to agree on both axes and the cross point. The bounded retry attempted 38 of 512 consecutive irrelevant tasks and tried again after 23 visits in the recovery control. Source acquisition cost 0.795 ms, portfolio calibration cost 3.737 ms, the common grid setup cost 2.008 ms, and the general specialized direct compile cost 0.673 ms. Composing the fixed-query direct map cost 1.452 ms. The separately compiled certificate cost 1.143 ms and produced no general win over prefetched recovery.

The table measures cold elapsed time in milliseconds on **varying query locations**, including exclusive setup. Specialized direct is the fastest conventional arm on each shown panel.

| Seed and regime | Specialized direct | Prefetched recovery | Prefetched with bounded retry |
| --- | ---: | ---: | ---: |
| 916879 · coherent | 16.529 | 14.517 | 14.613 |
| 916879 · stationary | 15.853 | 15.600 | 15.441 |
| 916879 · drifting | 15.905 | 15.915 | 15.857 |
| 916879 · irrelevant and alias | 15.436 | 18.761 | 16.862 |
| 916879 · axis and cross aliases | 16.713 | 16.286 | 16.871 |
| 728834 · coherent | 16.754 | 14.272 | 14.433 |
| 728834 · stationary | 15.949 | 15.357 | 15.489 |
| 728834 · drifting | 15.746 | 15.880 | 15.827 |
| 728834 · irrelevant and alias | 15.206 | 18.404 | 16.251 |
| 728834 · axis and cross aliases | 16.798 | 16.007 | 16.623 |

The prefetched algebra saved 12.3–14.1% in paired cold time on the coherent varying-query streams and won all 18 pairs. The signature-only control with inversion does not reproduce this saving. Strong direct specialization catches up under regime drift. In distractor-heavy varying panels, the retry mechanism reduces the 21–22% prefetched slowdown to 7–8%. The composed fixed-query direct operator catches up in the coherent case and leads consistently in the other fixed-query panels. The result supports a bounded reuse opportunity when query locations vary and the acquired template often applies. A context retry policy alone cannot predict structural persistence. [Paired timings and counters](paired.json)

## Native law counterexample

The public Desktop 0.73.0 portable WEAK runtime and the current portable library produce the same first-contact witness. Seven independent legal rest-channel inputs `1/8` through `7/8` give exactly `3d/4`. A polynomial of degree at most six agreeing at those points must coincide with that line everywhere along the rest axis. The eighth chosen input, `11/8`, gives `31/32`, while the polynomial extension requires `33/32`. The difference is exactly `−1/16`. Negative drives verify the odd symmetry of the same contact witness. The fixed-point model uses `Context::SCALE = 2^37`; division by 32 is exact. This rejects the global degree-six premise for the native contact branch. It gives no basis for adding the interpolator to the application. [Native receipt](native-results.json)

## Replay

Keep this directory beside the published `cumulative-prerequisite-routing`, `nonlinear-coordinate` and `affine-coordinate` reproducibles. Python 3.11 and its standard library suffice. The evaluation emits full per-run rows; `summarize.py` preserves paired times and verified outcome counts in a compact receipt.

```sh
python3.11 -B evaluate.py --repeats 9 > local-results.json
python3.11 -B summarize.py local-results.json > local-paired.json
```

For the native control, use the `souldex/vendor/soul-runtime` source directory from the public Desktop 0.73.0 archive or the current equivalent portable crate. Build in a temporary directory outside the checkout.

```sh
rustc --edition 2021 --crate-type rlib --crate-name soul_runtime -O \
  "$SOUL_RUNTIME_SRC/lib.rs" -o /tmp/libsoul_axis_runtime.rlib
rustc --edition 2021 -O --extern soul_runtime=/tmp/libsoul_axis_runtime.rlib \
  weak_counterexample.rs -o /tmp/soul_axis_witness
/tmp/soul_axis_witness | diff -u native-results.json -
```
