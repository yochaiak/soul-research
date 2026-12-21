# Compose exact margin repairs acquired from earlier work

An exact feasible repair produces a sparse edge patch `p` and its signed marginal change `d`. If `A` is the incidence matrix, then `Ap = d`. The learner retains a bounded integer echelon basis of earlier verified pairs `(d, p)`. During a new request it tries to express the current `d` as an integer combination of those directions. It applies the same coefficients to the patches and checks that every touched cell remains strictly inside its current bounds. Only after the ordinary receiver checks the complete requested signed change may it reuse the prior exactness mask. A route that leaves the span or exhausts current slack uses the conventional path.

The receiver starts with exact authorized support, integer bounds and signed margin evidence. It finds a synthetic feasible witness and attempts to reserve uniform slack before routing, with both costs charged when a fallback is needed. All strategies receive that same setup and the same nine donor requests. The producer generates structured stencils internally and supplies only signed changes. Hidden actual cells and independent directed classification grade every revision. The basis knows integer addition and a unit-pivot elimination procedure. It receives no stencil labels, oracle answers or latent basis.

## Held comparisons

Each panel has four workloads, three seeds per workload, and 55 held revisions after acquisition. The workloads contain fresh compositions, a midstream change in stencil families, unrelated requests and compositions near tighter margins. Each panel checks 736,560 held cell classifications per arm. The scored time includes the initial witness, warm representation, donor work, cache updates, all failed attempts, any reacquisition and answer lookups. The 32-entry and 1,024-nonzero-term limits bound each learned sparse cache. Those counts are logical storage rather than a physical-memory measurement.

The initial panel compares ordinary warm flow, a normalized whole-request cache, a decomposition into reusable source-to-sink paths, and the previous study's reserve-weighted spanning forest. The standalone integer basis won one held composition stream against these controls and spent more time on most other streams. A second panel added a guard with a conventional weighted forest fallback. That hybrid reduced the pressure-workload medians by 14.5%–15.9% against the initial controls. The final panel uses a fresh seed set and gives both conventional memoizers that same weighted-forest fallback.

| Final held regime | Lifetime time change for the hybrid versus fastest tested comparator, by seed |
| --- | --- |
| Compositions | 1.6% lower, 3.1% higher, 5.8% higher |
| Shift | 4.0% higher, 0.7% higher, 3.5% higher |
| Unstructured | 1.7% higher, 2.6% higher, 1.2% lower |
| Pressure | 10.7% lower, 17.4% lower, 6.0% higher |

The hybrid found applicable composed repairs on 164 of 165 final composition requests and none of the unrelated requests. It answered every exact cell consistently with the independent receiver across all three panels. Gains under pressure depend on the retained patches fitting currently certified slack. The two favorable pressure streams confirm a restricted benefit over stronger equally informed controls, while the third shows variability. Integer elimination, memoization and the weighted forest are ordinary algorithmic ingredients. This result measures whether the acquired representation pays for itself under this particular receipt workload. [Initial pairs](paired-learning.json) · [Hybrid pairs](paired-hybrid.json) · [Stronger-control pairs](paired-strong-controls.json)

## Replay

Run offline with Python 3.14 and the sibling batch reproduction as the exact reference implementation. The checked request outcomes are deterministic. Host timings vary.

```sh
python3.14 -Bs check.py
python3.14 -Bs experiment.py ../batch-overlap-identification --width 24 --held 55 --repeats 5
python3.14 -Bs experiment.py ../batch-overlap-identification --width 24 --held 55 --repeats 5 --seeds 90001 94019 99101 --hybrid
python3.14 -Bs experiment.py ../batch-overlap-identification --width 24 --held 55 --repeats 5 --seeds 100109 101363 109007 --hybrid --stronger-controls
```
