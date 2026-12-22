# Recovering and reusing a nonlinear coordinate

The prior equal-response WEAK study recovered a linear projection. This study lifts observed pairs into progressively richer arithmetic features and recovers a quadratic coordinate when the linear proposal fails. The learned coordinate transfers to four changed response laws within each controlled environment. A separate stock Desktop replay tests what happens when the same idea encounters the published WEAK contact law.

## Mechanism

An observation supplies two input quantities and an exact output. The learner first compares `(x,y)` and then `(x,y,x²,xy,y²)` within each equal-output group. If the response is injective on the observed coordinate values, every within-group difference is orthogonal to the true coefficient vector. When the differences have rank one less than their width, the remaining direction is unique up to scale. A small integer elimination proposes that direction. A separate pass checks every observed group, then fits a one-variable polynomial response of degree at most three and checks all observations. Future tasks reuse the coordinate and fit their own response polynomials. The programs supply the allowable features, maximum degrees, exact elimination, minimum group support and source/target task boundaries. No coefficient, nonlinear term selection, coordinate orientation or response coefficients are supplied.

The benchmark independently generates two two-input environments with hidden coordinates `7x+3y²` and `4x−2y+3x²+5xy`. Changing the coefficients in their one-variable response generates the follow-up tasks. Both topologies lack a consistent linear direction in the selected observations. The identical input axes are preserved across each transfer. No axis matching or transfer between the two different coordinates is supplied as a learned result.

The conventional controls use the same observation rows. Dense interpolation obtains a full bivariate map by adaptive exact elimination. Grid interpolation uses the strongest available geometry of those same rows, fitting univariate Newton models on descending-length scanlines. An additional conventional reuse arm derives the latent coordinate from the exact grid-interpolated source map by functional decomposition and reuses it for all subsequent responses. If the leading source degree is `2k`, the two leading homogeneous components are `H=cQ₂^k` and `G=ckQ₂^(k−1)Q₁`. The first two derivatives of `H` along a scanline and two exact evaluations of `G/H` recover the relative coefficients of `Q₂+Q₁`. This control acquires and exploits the same reusable structure without equal-response differences.

## Results

For each topology and seed, every method received 140 source observations and 72 observations for each of four changed tasks. Every method predicted all 6,020 held outputs across the four panels, covering 3,704 distinct task/point instances. Held probes include independently sampled rational interventions along either axis and distant integers. Every held point lies outside the acquisition lattice. Rotated timing order was used across 12 repeats per panel. Wall times include conversion into intermediate representations, acquisition, training parity, hot evaluation of all mixed held queries, and an independent polynomial identity check. The generated observation streams and held ground truth are shared and prepared outside timing. No tool, model inference, application process, or device energy measurement is represented.

| Hidden coordinate | Seed | Lifted reuse | Grid interpolation + decomposition reuse | Grid interpolation each task | Dense interpolation each task | Paired saving vs strongest control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Square | 153397 | 2.524 ms | 2.909 ms | 5.385 ms | 58.919 ms | 12.9% |
| Square | 190121 | 2.564 ms | 2.949 ms | 21.682 ms | 59.244 ms | 12.6% |
| Cross term | 153397 | 2.983 ms | 3.483 ms | 7.146 ms | 60.626 ms | 13.4% |
| Cross term | 190121 | 2.969 ms | 3.424 ms | 22.952 ms | 60.564 ms | 13.1% |

The saving against the strongest matched control appears primarily during initial acquisition. It occurred in all 48 paired runs. The median source fit is 0.240–0.272 ms for equal-response lifting and 0.661–0.748 ms for conventional functional decomposition. Grid interpolation fell back to dense interpolation on some subsequent tasks where the rows did not supply enough scanlines. Both reuse methods can store five small primitive integer coefficients and the current one-variable response. Once the coordinate has been identified, they do equivalent subsequent work. This is a bounded constant-factor software timing result on Apple silicon.

## Intervention certificate and limits

Within the declared rational polynomial class, two bivariate maps of total degree at most six are identical if they agree at 28 points on a triangular lattice. For a candidate difference, seven zeros on row `y=0` force the entire row to vanish, giving a factor of `y`. Six zeros on row `y=1` force the remaining degree-five polynomial to vanish along that row, giving a factor of `y−1`. Factoring the subsequent rows would require seven distinct linear factors in `y`, so a degree-six difference is zero. The grader uses this certificate after fitting. The authority still has to provide the 28 exact outcomes. Over the unrestricted degree-six class, any smaller set of observations leaves a nontrivial kernel because there are 28 monomial coefficients. This limit does not apply when a smaller structural class has been established independently.

In the changed-coordinate control, the old coordinate is still correct on the training line. The reuse procedure accepts all 11 observations there, gives wrong predictions for all 55 held interventions, and fails the independent certificate. With diverse observations the same changed coordinate is rejected. The original response fit makes 99 wrong predictions out of 121 under the frozen changed law. The learner also abstains when all source responses are distinct or when an even response merges opposite coordinate values. Conventional interpolation solves both controls. The source condition therefore depends on useful equal-response evidence, diverse interventions and the declared degree bound.

## Stock Desktop WEAK replay

The replay links the published Desktop Context and uses three generated pulse panels. The first contact reads the drive and prior first resident and emits the resident change. The runtime keeps it in the exact scaled integer representation. The observer also checks conserved energy after each pulse. The source has 1,536 observations and 1,345 distinct input pairs. Under narrow inputs, lifting recovers `(1,−1)` and predicts all 1,290 source-unseen held contact changes exactly. A direct arithmetic control gives the same `3(d−a)/4` update. Drives have magnitude at most four eighths in that panel, so both drive and prior resident stay within half a unit and the slip remains within the linear region. There is no supplied language-model score, source-selection decision, or deployed policy change in this experiment.

The same frozen response is wrong on 616 of 1,486 source-unseen wide contacts. Refitting the single-coordinate, globally polynomial learner abstains on the wide panel because equal responses can cross contact-law branches and its global response model cannot certify them. The earlier piecewise WEAK study addresses the wider fixed law separately. [Native results](native-results.json)

## Reproduction

Run `python3.11 -B evaluate.py --repeats 12 > local-results.json` with only the standard library. The study uses exact Python integers and rational arithmetic. The JSON records all timing and count samples. [Recorded results](results.json)

For the native stock replay, set `desktop_archive` to the verified Desktop 0.73.0 source archive. Extract and compile its unchanged portable runtime, then compare the generated receipt. The same identity receipt was checked byte for byte on the private development runtime and the published vendored source. [Desktop source and checksums](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
scratch=$(mktemp -d)
tar -xzf "$desktop_archive" -C "$scratch" souldex/vendor/soul-runtime
rustc --edition 2021 --crate-type rlib --crate-name soul_runtime -O \
  "$scratch/souldex/vendor/soul-runtime/src/lib.rs" --out-dir "$scratch"
rustc --edition 2021 -O observe.rs --extern soul_runtime="$scratch/libsoul_runtime.rlib" \
  -o "$scratch/observe"
"$scratch/observe" > "$scratch/observations.txt"
python3.11 -B native_check.py "$scratch/observations.txt" > "$scratch/native.json"
cmp native-results.json "$scratch/native.json"
```
