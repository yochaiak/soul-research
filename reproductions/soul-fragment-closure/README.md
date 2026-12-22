# SOUL assembles certified programs for unseen physical itineraries

SOUL acquires one- and two-push fragments of its previously learned WEAK motion and ledger. Each fragment carries symbolic output expressions and exact entry constraints. A fragment's contact itinerary is the sequence of region pairs used in its two contacts per push. A separate command-only pilot uses the frozen learned law to find recurring longer itineraries with available fragments. It reads no native outputs during that pilot. The acquisition rule admits only those recurring longer itineraries absent from its physical exposure history.

## Composition and scope

For consecutive fragments, the second fragment's input residents become the first fragment's affine output expressions. The pulse positions in both fragments remain free. The compiler substitutes those expressions into the second fragment's guards and outputs. The two heat changes, discarded and supplied increments, and event counts compose additively. A symbolic check verifies that the learned energy identity is preserved by the composition. The emitted terminal program computes the final positions, heat, supply and event count and recovers discarded energy from that independently checked invariant.

The scope of the composed program contains the pulled-back region inequalities and the concurrent integer grid constraints. The compiler proves that the free-command coefficients vanish modulo each quarter-grid divisor. It lowers the resident-grid conditions to exact coupled residues and checks the remaining branch intervals at entry. A table derived from the same guards eliminates the second resident from constraints involving the first two commands. Exact interval feasibility for the first resident rejects impossible command/template pairs before attempting the full certificate. The box constraints are the native resident envelope. This index preserves every possibility allowed by the full entry conditions.

## Verified acquisition and execution

Physical exposure yields 17 primitive region-pair updates and 134 verified two-push fragments. A pilot of 6,144 supplied legal pulses yields 455 recurring candidate itineraries absent from physical exposure. The retained 48 programs contain nine four-push and 39 six-push itineraries. Each is assembled from the verified two-push fragments. The acquisition receipt records the time spent composing, lowering and constructing the dispatch index.

An independent native audit executed the pilot after the programs were frozen. It checked all 48 programs over 305 applicable terminal results and confirmed that their exact dispatch conditions preserve those uses. The two held command streams contain 768 new channels. SOUL uses 207 composed programs on 1,148 pulses. Each used itinerary and its full command word are absent from physical exposure. All 90,776 recorded committed state values match the native readout. The common SOUL executor uses its acquired single-push law at the remaining positions. The composed programs serve terminal requests for legal pulse blocks with qualified entry state. [Acquisition and time ledger](acquisition.json) · [Exact execution](results.json)

An independently seeded physical exposure and command-only pilot acquire a second set of 48 previously unobserved itineraries. The independent native audit checks 335 applicable terminal results, covering each emitted program. On the two separate held streams this acquisition uses 289 composed programs covering 1,470 pushes. Full word and itinerary novelty hold for each of these uses. [Second acquisition](repeat-acquisition.json) · [Second execution](repeat-results.json)

## Replay

Use Python 3.11 or later, Rust and the vendored WEAK runtime from the published archive. Run from this study's directory with the sibling Research studies present. [Published runtime archive](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
tar -xzf /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz souldex/vendor/soul-runtime
rustc --edition 2021 --crate-type rlib --crate-name soul_runtime -C opt-level=3 \
  souldex/vendor/soul-runtime/src/lib.rs -o libsoul_runtime.rlib
rustc --edition 2021 -C opt-level=3 --extern soul_runtime=libsoul_runtime.rlib \
  ../soul-full-weak/trace.rs -o trace
rustc --edition 2021 -C opt-level=3 --extern soul_runtime=libsoul_runtime.rlib propose.rs -o propose
./trace 290218785 512 > discovery.csv
./trace 963943101 192 > exposure.csv
./propose 84710549 252337 384 commands > pilot-commands.txt
export PYTHONPATH=../soul-full-weak:../soul-composed-contacts:../soul-dynamic-hinges:../soul-fused-programs:../soul-parameterized-motion:../soul-lattice-execution
python3.11 -B build_closure.py
./propose 84710549 252337 384 > pilot-authority.csv
./propose 84710549 79948113 512 > held.csv
./propose 24941217 6004351 256 > held-second.csv
cp ../soul-full-weak/machine.rs ../soul-lattice-execution/operator.rs .
rustc --edition 2021 -C opt-level=3 closure.rs -o closure
./closure
```

The timing receipt measures the local end-to-end terminal loop. The invariant and scope checks remain in the executor.

For the second run use exposure seed 58188423, pilot seed pair 130065 and 34925321, held seed pair 130065 and 563109145, and second-held seed pair 3122777 and 54090482. The pilot verification uses the same seed pair as the command-only pilot.
