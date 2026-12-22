# SOUL grows an exact hinge program from experience

SOUL acquires scalar input and output observations. It develops a program of the form `m*x+b + sum(delta*max(0,x-knot))`, choosing its size, coefficients and knot locations from the observations. The scalar coordinate, exact numbers and continuous affine-hinge vocabulary are supplied. The learner receives no list of knot positions and no fixed number of pieces while it acquires that program.

Consecutive observations determine secants. When two neighboring secant slopes differ, the open span of the three points must contain a slope change for any continuous piecewise-affine response. Disjoint open spans bound the minimum number of changes. Taking spans in increasing right-end order gives the maximum such disjoint count. Every noncollinear triple contains a pair of adjacent unequal secants, so this pass only needs contiguous triples.

The compiler identifies collinear runs of at least four observations. For each two adjacent runs it checks noncollinearity between the penultimate point of the left run and the second point of the right run. These forced brackets leave two middle anchors between neighboring breaks. When the minimum count reaches an independently trusted piece bound, every required slope change is confined to its bracket. The untouched anchors determine each line. Continuity fixes the intersection between neighboring lines, and each hinge adds exactly the resulting slope change.

A new known-point value invalidates the old law. SOUL keeps the previous knot locations to choose early probes in the new scope. Unobserved positions receive a certified value only when the checked evidence exhausts a trusted piece bound. The example with a concealed triangular change leaves all nine observations intact. Without a valid bound, the learner withholds the affected unsampled output.

## Observations and held checks

Three generated epochs reveal 4, 6 and 8 regions from 20, 43 and 65 observations. The first query of each new epoch rechecks the earliest previously observed coordinate and detects a changed value. All 259 unobserved integer coordinates receive exact answers after the applicable scope bound is supplied. Each compiled program contains only its fitted line and hinge terms.

In a passive trace from the published WEAK Context, 103 legal pushes supply 96 distinct signed inputs. SOUL infers all seven signed first-contact regions and their six rational boundaries. The recovered slope changes occur with opposite increments at reflected positions and the response is zero at the origin. These coefficients establish odd symmetry of the fitted law. Symmetry is derived after acquisition from the signed inputs. The 8,192 checked receipts come from a held seed. Of those receipts, 7,469 lie at 4,773 distinct signed inputs absent from the acquisition sample. The checked observable is the first contact transfer.

## Replay

Build the small trace reader with Rust and the published vendored runtime. The trace reader drives legal Context pushes. Python 3.11 runs the learner and grades the held receipts. [Desktop source and verification files](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
tar -xzf /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz souldex/vendor/soul-runtime
rustc --edition 2021 --crate-type rlib --crate-name soul_runtime -C opt-level=3 \
  souldex/vendor/soul-runtime/src/lib.rs -o libsoul_runtime.rlib
rustc --edition 2021 -C opt-level=3 --extern soul_runtime=libsoul_runtime.rlib \
  native_trace.rs -o native-trace
./native-trace 674417935 128 > passive-native.csv
./native-trace 921133015 512 > held-native.csv
python3.11 -B verify.py > local.json
```

The result contains the discovered regions, numbers of observation and held coordinates, and exact authorization boundary. Runtime timings depend on the host. [Evidence](results.json)
