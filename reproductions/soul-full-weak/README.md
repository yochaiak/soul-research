# SOUL learns, checks and transports the full WEAK readout

SOUL uses the two projections and the shared contact program it acquires from ordinary signed Context traces. It then learns the remaining public outputs. The fitted features are the raw command, the two acquired slip coordinates and the two acquired transfers. SOUL increases a generic exact polynomial basis through degree two for changes in heat, discard, supply and observation count, and for current remaining energy. It solves the additive per-region event flags from the observed total nonlinear increments. Individual contact flags are unobserved during acquisition.

The two seeded source traces identify all five ledger expressions and all seven event flags. The exact system reaches rank 21 over the degree-two feature basis and rank seven over the paired region-incidence vectors. The first source reaches that point in 128 ledger observations already available in the joint motion trace. The inferred output laws express discarded and supplied energy as individual linear squares and remaining energy as two linear squares. The integer compiler extracts those factors from their exact coefficients.

A separate invariant is recovered as the primitive normal to observed energy states. On the learned fields it reads `heat + discarded + remaining = supplied`. The independent symbolic check proves that the learned changes preserve this relation in every supported Context push. The compiled state machine recomputes the relation before committing the new state. The compiler proves bounded intermediates for the full sixteen-push horizon.

The authority check uses the published contact formula and exact signed quarter-grid endpoints for motion, formal polynomial identities for energy, and the physical branch threshold for flags. The acquired Rust program verifies **524,288 state values** over two seeded Context replays. Each replay supplies 8,192 complete held prefixes and 24,576 forked pushes. The scoped checks cover invalid input, off-grid state and an exhausted channel. The recorded times measure local full pushes, including the invariant check. [Native acquisition](results.json) · [Native execution](compiled-result.json) · [Second execution](repeat-compiled-result.json)

## Transfer and an acquired boundary inquiry

The [motion transfer](../soul-scope-transport/) uses five ordinary Boolean Scope pushes to infer the scale ratio `3/8` and the command gain. Active Scope calibration supplies one energy increment to identify command amplitude. The energy expressions can then be written in raw physical coordinates by substituting the source drive coefficient. Each energy term is homogeneous quadratic in the raw drive, slips and transfers. The same acquired coefficients and invariant therefore operate on the rescaled target motions.

The event flag has a separate identification problem. The native signed Context switch positions lie between points of its quarter lattice. After unit transport, both switching points land on the Scope lattice. Source observations leave the event value at each newly reachable equality undetermined. The initial right-cell rule gave an incorrect event count at an exact Scope boundary. The final learner detects both unknown values before compiled target execution, searches legal prefixes using the frozen motion program, and selects an ordinary one-step inquiry for each sign. The paired aggregate increments resolve both equality flags to zero. The probe planner receives the target motion program and the newly reachable coordinates.

Five motion-calibration pushes and two boundary readouts use six distinct target prefixes. The compiled Scope state machine verifies all **131,064 other legal prefixes** through length 16 and all **1,048,512** associated readout values, including every one of the 65,536 terminal histories. Target heat-loss coefficients are inherited from the source fit. The scope is the fixed, published Context/Scope pair and the documented 16-command horizon. [Full target receipt](scope-result.json)

## Replay

Use Python 3.11 or later, a stable Rust compiler and the published vendored portable runtime. The command examples run from this study's directory with its sibling Research studies present. [Published portable source archive](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
tar -xzf /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz souldex/vendor/soul-runtime
rustc --edition 2021 --crate-type rlib --crate-name soul_runtime -C opt-level=3 \
  souldex/vendor/soul-runtime/src/lib.rs -o libsoul_runtime.rlib
rustc --edition 2021 -C opt-level=3 --extern soul_runtime=libsoul_runtime.rlib trace.rs -o trace
./trace 290218785 512 > discovery.csv
./trace 22401217 512 > held.csv
./trace 240402 48 fork > forks.csv
export PYTHONPATH=../soul-composed-contacts:../soul-dynamic-hinges:../soul-lattice-execution:../soul-scope-transport
python3.11 -B verify.py
python3.11 -B build.py
cp ../soul-lattice-execution/operator.rs .
rustc --edition 2021 -C opt-level=3 compiled.rs -o compiled
./compiled
python3.11 -B scope_transfer.py --research .. \
  --archive /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz
```

Seeds `918273645`, `728398237` and `9327111` reproduce the second signed Context acquisition, held trace and forks. The compiled receipts keep timing distinct from exact evidence.
