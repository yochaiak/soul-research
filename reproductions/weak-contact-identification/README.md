# Learning the WEAK contact coordinate from passive observations

A first-contact model receives only an incoming drive, the previous first resident value, and the observed change to that resident. The training set has 4,096 acquisition rows from 256 complete portable WEAK channels. It includes 3,486 distinct input pairs. The learner searches eight primitive integer projections with coefficients bounded in magnitude by two, rejecting a projection if equal keys have different observed changes. It sorts the remaining projected keys and fits exact affine lines wherever at least three consecutive knots are collinear. Predictions stay inside those sampled line intervals and abstain when an exact integer result is unavailable.

The only source-consistent projection for WEAK is the drive minus the resident value. Seven observed affine intervals cover all 2,566 distinct projected source keys. The projected coefficient, interval endpoints and line coefficients come from observations. The two state inputs, finite projection grammar, exact arithmetic and interval fitting procedure are supplied. The model estimates the response between observed knots. Exact branch locations outside coverage and behavior under a changed law require separate evidence.

## Held evaluation

| Holdout | Exact predictions | Held rows | Abstentions | Wrong predictions |
| --- | ---: | ---: | ---: | ---: |
| First contact, unseen input pair | 9,716 | 9,726 | 10 | 0 |
| First contact, unseen projected coordinate | 7,023 | 7,033 | 10 | 0 |
| Second contact, unseen pair, supplied true carrier | 11,890 | 11,894 | 4 | 0 |
| Second contact, unseen projected coordinate, supplied true carrier | 10,195 | 10,199 | 4 | 0 |

A separate rollout starts at rest and feeds the carrier predicted by the first contact into the second. It uses the supplied conservation relation and compares both resident values, spent energy, supplied energy and heat with the portable runtime after each predicted pulse. It completed 754 of 768 held channels in the first seed and 749 of 768 in a separate seed. It verified 12,189 and 12,155 pulse prefixes out of 12,288 per seed with zero wrong predictions. The remaining channels stop at the first abstention. The nonlinear-event count lies outside this fit.

For a different generated response that clips twice the drive plus the resident, the same learner selects that coordinate and three affine intervals. It predicts 9,720 of 9,726 held rows exactly and abstains on six. When the response gains a second input dependency, refitting rejects all eight projections. A frozen WEAK fit on that changed law predicts 7,830 of 9,726 held rows incorrectly, gets 1,886 correct and abstains on ten. The frozen experiment shows why source consistency alone cannot establish live validity. [Recorded results](results.csv)

## Reproduce offline

Use Rust and the verified SOULDEX Desktop 0.73.0 source tarball. In a disposable copy of this directory, extract its vendored runtime and run the exact driver. This procedure produced byte-identical results using the public runtime and the current development portable Context. [SOULDEX Desktop source and checksums](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
tar -xzf /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz souldex/vendor/soul-runtime
cargo run --offline --locked --release --quiet -- --contact-only > observed.csv
cmp results.csv observed.csv
cargo run --offline --locked --release --quiet > full-observed.csv
cmp full-replay-results.csv full-observed.csv
```

The output has nine columns. For an `input` line, the middle fields give tested projections, surviving projections, source rows, distinct source pairs, and unseen held rows. A `selected` or `source-fit` line gives the two projection coefficients, projected knots, covered knots and line count, followed by correct and incorrect predictions. The `distinct` and `unseen-coordinate` lines give their denominators in the seventh column. In a `rollout` line, columns five through nine give channel count, fully completed channels, potential pulse steps, correct pulse steps and wrong pulse steps.


## Learning the nonlinear event count from aggregate receipts

The original first-contact fit also supports recovery of a latent binary flag for each of its seven inferred intervals. Each source transition supplies one observed total for both contacts. The learner assigns the two contacts to intervals and solves the additive constraints over both binary flags exactly. It uses 4,094 source transitions with 17 distinct ordered interval pairs. Two source transitions fall outside the fitted intervals. Holding only total-one observations leaves two complementary assignments. Introducing a conflicting total eliminates every assignment. The unconstrained first-position and second-position flag tables also each resolve to the same pattern in their unique joint assignment. The flag values and observed interval pairings come from experience. The Boolean-per-interval and additive structures are supplied.

The resulting model predicts the second carrier and advances both residents from its own previous state. On three seeds it completes 754, 749, and 752 of 768 histories with exact agreement on all six receipt fields, including the nonlinear count. It abstains on 49 histories and produces zero wrong accepted steps. The grader checks 36,513 predicted pulse steps, including nonlinear events in every completed history. The positive result covers this WEAK law and these generated valid observations. The previously recorded frozen-fit drift failure still applies. [All-field replay results](full-replay-results.csv)


The independent checker compares each fitted line and observed flag with all intersecting signed branches of the published WEAK contact law. It uses the quarter-grid, where a slip has the form `4k`, and evaluates both ends of each intersection. Equality of affine functions at those ends proves equality throughout that interval. The proof covers 263,590,324,997 of 274,877,906,945 points on the bounded mathematical grid. Reachability of individual grid points is outside that count. Both a changed coefficient and a changed event flag fail the certificate. The replay guards the grid domain and abstains outside the certified intervals. This certificate is tied to the known immutable law. It does not certify the changed-law experiment.

## Deriving the projection from repeated responses

The full six-field replay uses a projection proposed from the source observations. For each group of inputs with the same observed response, the learner takes the primitive integer normal to the difference between a fixed representative and another input. It normalizes the direction and counts support across distinct response levels. A direction needs evidence from at least two levels, then goes through the same exact collision and affine-fit checks. The candidate directions come from those observed differences. The search uses linear projections and affine pieces as its representation.

In the WEAK source, 666 directions were proposed and 24 had sufficient support. Only the drive-minus-resident direction survived; it had evidence at 235 distinct source response levels. In a separate clipped grid with a response along `7a+3b`, the fixed eight-direction search had no fit. The observed-difference method proposed 763 normals, tested the 27 with sufficient support and retained only `(7,3)`. It predicted 5,098 of 5,106 source-unseen held pairs exactly, with eight abstentions and zero wrong predictions. The altered-dependence experiment proposed 458 normals and retained none of the 15 supported directions.

The equal-response proposal can contain incidental alignments from saturation or disconnected levels. It can also miss a real direction when its representative is poorly placed. Surviving the source test establishes consistency among the supported proposals. The independent quarter-grid certificate establishes validity of the admitted WEAK intervals under the frozen laws.
