# SOUL applies acquired transition programs to unseen commands

SOUL acquires a complete native WEAK motion and energy law and then observes 4,096 ordinary pushes in independently generated channels. It records the itineraries of contact regions. A reusable itinerary must recur in at least four distinct channels with at least four distinct command words. The learner retains a bounded portfolio of 48 such itineraries. The supplied window lengths are two through six and the previously acquired single-push program provides the arithmetic. Every command position in an itinerary becomes a free input to the synthesized program.

## Scope learned from a trajectory

For one witnessed region path, substituting each acquired contact's affine rule gives the final residents as affine functions of initial residents and free commands. Substituting the acquired energy expressions produces a quadratic heat function. Conservation determines discarded energy from the other learned changes. The compiler proves the symbolic ledger identity and checks a native exposure receipt before enabling each path.

The path's region conditions become affine inequalities in the initial state and free commands. The grid condition also follows from these same projections. After clearing binary denominators, the compiler checks that every command coefficient vanishes modulo the quarter-grid divisor. For every retained itinerary, this proves grid eligibility depends only on the initial two residents. It reduces those grid conditions to two coupled integer residue checks. Branch applicability still depends on the current commands and is checked by the emitted program at each admission.

The compiler emits straight-line forms for the final positions and a sparse grouped quadratic for heat. A prefix dispatch uses the first two witnessed contact-region positions to reach the admissible program table. Each candidate checks all its exact branch inequalities before returning a state update. The learned invariant supplies the remaining energy accounting. The exact integer intermediate bounds, legal command envelope and terminal readout contract remain in force throughout.

## Held execution and local costs

Two held native streams have 768 channels. There are **3,231** uses of the acquired parameterized programs. **1,952** uses cover a command word absent from every observed word of the same length, accounting for **7,181** pulses. All **45,248** values at committed checkpoints agree with the native readout. The rest of the supplied pulses use the acquired single-push program. The checker also exercises wrong scope, a nonlegal command, an invalid radix grid, an invalid invariant and an exhausted horizon. [Acquisition](acquisition.json) · [Checked execution](results.json)

The tested arm64 build uses 4,056 bytes of dispatch and recipe data. The 48 generated function spans occupy approximately 67,380 text bytes, including inter-symbol padding. The full test binary also contains the verification harness, standard runtime and the source-word audit catalog. The receipt records itinerary acquisition, emission, Rust compilation and warm complete-channel time separately. The command catalog serves only to grade whether a word was seen during acquisition. It provides no input to the dispatcher. [Binary footprint](binary-audit.json) · [Local compiler timing](local-build.json)

An independent acquisition seed learns another repertoire of 48 parameterized itineraries. Its two held streams use 1,972 programs on words absent from all exposure words of their length, covering 7,281 pushes with exact audited endpoints. The receipt records per-length use counts and the emitted text spans. [Independent acquisition](repeat-acquisition.json) · [Independent execution](repeat-results.json) · [Independent binary footprint](repeat-binary-audit.json)

## Replay

Use Python 3.11 or later and Rust with the published portable WEAK source. The working directory contains this study's files and the other Research studies remain available in adjacent directories. [Published WEAK source archive](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
tar -xzf /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz souldex/vendor/soul-runtime
rustc --edition 2021 --crate-type rlib --crate-name soul_runtime -C opt-level=3 \
  souldex/vendor/soul-runtime/src/lib.rs -o libsoul_runtime.rlib
rustc --edition 2021 -C opt-level=3 --extern soul_runtime=libsoul_runtime.rlib \
  ../soul-full-weak/trace.rs -o trace
./trace 290218785 512 > discovery.csv
./trace 729553510 256 > exposure.csv
./trace 1846517639 512 > held.csv
./trace 845792961 256 > held-second.csv
export PYTHONPATH=../soul-full-weak:../soul-composed-contacts:../soul-dynamic-hinges:../soul-fused-programs:../soul-lattice-execution
python3.11 -B build_parameterized.py
cp ../soul-full-weak/machine.rs ../soul-lattice-execution/operator.rs .
rustc --edition 2021 -C opt-level=3 parameterized.rs -o parameterized
./parameterized
python3.11 -B audit_binary.py parameterized
```

The Mach-O symbol audit uses the macOS `nm` interface. The recipe and scope proof uses only exact arithmetic. The CPU timings depend on the local device.

The independent acquisition and two held streams use seeds \`783146091\`, \`389712523\` and \`533628141\`.
