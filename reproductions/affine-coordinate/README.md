# Transferring a learned coordinate across unknown affine axes

The earlier equal-response learner inferred `Q(x,y)=7x+3y²` and the injective response `F(z)=z³+z+14` from 121 source observations. This experiment changes axes, signs and origin using three invertible affine maps hidden from the learner. It also tries unrelated and deliberately misleading target laws. All computations and authority observations are exact.

## Conditional acquisition

A target known to use the same response and parabolic quadratic class permits exact inversion of each observed integer output. The code recognizes strictly increasing linear or cubic polynomials by checking their coefficients. It then finds the integer coordinate by monotone search, with a bound of `2^48` in either direction. Given a trusted stable target scope, inversion yields `Q'(x,y)=f+dx+ey+ax²+bxy+cy²`. The homogeneous quadratic has rank one after an invertible affine change. Thus `b²=4ac`.

Samples at the origin and `(±1,0)` determine `f,d,a`. If `a≠0`, samples at `(0,1),(1,1)` determine `b,e+c`. Rank one then gives `c=b²/(4a)`. If `a=0`, the rank invariant gives `b=0`. Samples at `(0,±1)` determine `e,c`. A final invariant check excludes a zero quadratic part or absence of a linear component along the null direction. The learner obtains the target coordinate from five observations in both cases. The affine transform itself is generally nonunique in this representation.

The same-information full quadratic template control uses six independent points without using rank to complete a coefficient. A fixed-pivot conventional rank completion uses five if its first chosen axis is informative and six when that pivot vanishes. Conventional rank completion with the same adaptive pivot rule is algebraically equivalent and also uses five. The observation saving is attributable to a reusable structural invariant applied to choosing a probe, with no exclusive arithmetic advantage over equivalent conventional completion.

After transferring the coordinate, a newly changed response known to be a cubic takes four observations. The null direction of the quadratic increases the coordinate by a known nonzero constant because the linear term is independent. Sampling along that direction gives four distinct inputs to the one-variable interpolation. Four is also attainable by a conventional policy that selects any four distinct coordinate values. On each shifted case, the response was graded against the hidden mapped coordinate on all 96 held evaluations.

## Untrusted shift and negative controls

With only a stable total-degree-six promise, the five observations do not qualify a new law. Three conditional checks test the difference directly.

| Target | Five observations without its actual precondition | Full six without its actual precondition | Independently certified result |
| --- | --- | --- | --- |
| Unrelated quadratic outside the learned response image | Refused after the first sample | Refused after the first sample | Exact fallback |
| Changed rank, agreeing on the five sampled points | 96/96 wrong held outputs | Refused by the rank check | Exact fallback |
| Changed response, agreeing on all six sampled points | 96/96 wrong held outputs | 96/96 wrong held outputs | Exact fallback |

The prior-aware verified route arranges its acquisition points inside a common poised degree-six grid. It evaluates the remaining grid points, uses the rank-completed candidate only if all 28 grid observations match, and otherwise fits the general bivariate polynomial from those same cached observations. Every arm takes exactly 28 distinct observations, including the fallbacks. The declared degree and stable-oracle assumptions bind this certificate. Two degree-six maps agreeing on the triangular grid are identical by successively factoring the degree-lowering differences along each row. A smaller set leaves a kernel in the unrestricted 28-dimensional coefficient space.

## Measured cost

The table reports the median of 36 rotated runs in each scenario, in microseconds. All three models receive the same prior coefficients when applicable. Each timed run includes exact integer inversion or full-map interpolation, authority calculation, certificate checks where required, and evaluation of 96 held points outside the authority grid. All 288 compatible held evaluations per method across the three affine shifts agreed in each repeat. There is no application or physical energy timing in this generated study.

| Hidden shift | Conditional five | Conditional six | Conditional fixed pivot | Certified five | Certified six | Certified fixed pivot | Compiled direct grid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mixed axes | 46.0 | 48.4 | 46.4 | 68.5 | 68.1 | 65.7 | 144.4 |
| Flat first axis | 46.4 | 49.5 | 62.2 | 68.0 | 68.4 | 80.8 | 97.8 |
| Reflected axes | 54.5 | 55.1 | 54.4 | 78.8 | 77.0 | 75.2 | 161.4 |

The strongest direct control folds the fixed grid geometry into a precomputed exact interpolation map. Its warm timings exclude its 1.80 ms one-time setup and include query-specific interpolation, output construction and evaluation. An independent control matched 240 evaluations from 20 general degree-six rational maps. The uncompiled direct interpolation arm takes 496–596 µs. The compatible prior-aware verified route saves computation relative to full interpolation while keeping all 28 observations. Its measured margin over the matched conventional reuse controls is confined to the flat-pivot case and a small difference against the six-point method. The common source fit took 0.288 ms from 121 available observations. Training-data generation and any real remote authority latency lie outside these measurements.

On unrelated, wrong-rank and wrong-response panels, the fully checked adaptive route took 59.7, 172.9 and 173.4 µs. The compiled direct control took 57.6, 145.3 and 143.7 µs. There were no wrong published values under the declared full polynomial certificate. These losses matter in a stream where past structures often fail to transfer.

## Offline replay

Keep this reproduction beside `nonlinear-coordinate`, which supplies the preceding exact learner. Run `python3.11 -B evaluate.py --repeats 36 > local-results.json`. The numerical outcomes, authority counts and route choices are deterministic. Timings are local software measurements on Apple silicon. [Observed results](results.json)
