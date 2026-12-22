# SOUL revises a learned contact law after changes

At a new epoch, the learner starts by reading current values at the previous certificate's witness locations. It attempts a new certificate from those observations. When that is insufficient, it samples the largest remaining gap among accessible coordinates, extracts new collinear regions, and applies the same certificate. At most 56 observations may be acquired. An epoch in which evidence is insufficient uses the exact current authority for the requested outputs.

The response shape is a continuous scalar law with at most four affine pieces over the integer lattice. The implementation admits integer slopes. Neither the slopes, their signs, their offsets nor the kink positions are supplied. Three disjoint noncollinear triples force three different kinks; two anchors between successive forced kink intervals determine each local affine line. The relations are re-inferred at every epoch. Every world in this run has a different law from the preceding world. An epoch boundary and whether the four-piece scope is trusted are supplied by the environment. The acquired code learns where to look and checks whether the earlier observation geometry still gives enough information.

| Generated regime | Epochs | Certified | Observations to certification | Requested outputs |
| --- | ---: | ---: | --- | ---: |
| Nearby changes | 126 | 126 | Median 11, range 11–23 | 10,080 |
| Displaced kinks | 42 | 42 | Median 31, range 27–39 | 3,360 |
| Unrelated slope shapes | 42 | 42 | Median 11, range 11–23 | 3,360 |
| Return to earlier geometry | 42 | 42 | Median 11, range 11–23 | 3,360 |
| Interiors unavailable | 42 | 0 | Authority fallback | 3,360 |
| Declared outside four-piece scope | 42 | 0 | Authority fallback | 3,360 |

The three 112-epoch sequences return all 26,880 requested values exactly. SOUL predicts 20,160 after certification and obtains 6,720 through exact fallback. Of the 252 certified epochs, 139 rely on earlier witness coordinates with newly observed values and 113 discover new witness locations. It makes 6,491 acquisition observations, including 2,841 observations at previously discovered coordinates. Each physically moved kink is independently checked against its authored value prior to declaring correctness.

In the inaccessible-interior case, an explicit alternative with four pieces matches the whole observable domain and disagrees inside. The two displaced knots preserve the tail intercept exactly. A separate deliberately false scope retains the same 11 witnesses after three hidden kinks are added. The independently held refutation catches the resulting wrong extrapolation. With a truthful cap contract, each declared above-cap epoch falls back immediately. These controls demonstrate which premises must remain true for the certificate.

The fixtures are exact generated mathematical environments. Recorded times measure local Python execution. The local Python wall times charge acquisition, witness ordering, refitting, certification, prediction and exact fallback. Workload generation and experimental correctness grading run outside that interval. The run retains one bounded witness set between epochs, with no cross-epoch store of observations or answers.

```sh
python3.11 -B experiment.py > local.json
```

The JSON retains three independent seed traces, per-regime counts, every successful readiness count, elapsed times and the blind scope-refutation receipt. Measured wall times vary with processor conditions.
