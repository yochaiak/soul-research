# SOUL learns reusable terminal programs from recurring physical trajectories

SOUL acquires its full WEAK state update from ordinary observations, then recognizes recurring pulse words and contact-region paths in separate completed channels. It considers words of length two through six. A program can be retained after that word and region path have occurred in three distinct source channels. Selection uses the pulse span and support in observed channels. The tested capacity is 72 programs. The trace producer constructs a small recurring vocabulary from a seed and mixes its pulse words with fresh legal pulses. SOUL receives only the resulting physical observations.

## What an acquired program computes

For a selected word, SOUL treats the initial two residents as variables. It substitutes the learned affine expression for each observed contact region into the next acquired projection. This composes the two final positions as affine forms and the net heat as a quadratic form. It derives the total supply and event count for the word. The compiler symbolically checks that the learned conservation identity holds after substitutions. The resulting terminal program computes final remaining energy from the new positions. The learned invariant determines discarded energy from the other changes. The whole update commits after eligibility and exact arithmetic checks.

Each contact also supplies a condition on the initial residents. Its pulled-back raw coordinate must lie inside the region used during compilation and on the signed quarter grid. After clearing a binary denominator, grid membership is an integer congruence. The compiler intersects all such constraints by parameterizing the integer solutions with two columns. A compatible modular equation lets it substitute one column parameter and retain a full-rank basis for the survivors. A Bézout transformation returns a triangular basis. At execution the initial first resident fixes one integral quotient, and the second resident must satisfy the associated residue.

The affine region inequalities give half-planes in the two initial residents. Because both residents and every admitted raw contact coordinate are integral, the compiler can use inclusive integer bounds. It removes any half-plane implied by the others and by the resident envelope. Exact clipping of the envelope proves implication at the remaining polygon vertices. The compact scope contains the two coupled residue checks and the retained cuts. The exact intermediate bounds justify the compiled fixed-width operations. The standalone scope test checks 320,000 conditions against literal integer constraints, including a deliberate inconsistent grid.

## Standalone terminal replay

From 4,096 ordinary exposure pushes, SOUL retains 72 programs covering 46 pulse words. Their runtime table and scope occupy 22,896 bytes in the measured arm64 build. The recorded source-start identities are stored in a separate audit table and are consulted only by the verifier. The tested programs use at most five planar cuts plus the coupled residue.

The acquired scope admits 1,010 programs across 512 new channels using the source vocabulary. For 1,009 of those uses, the initial coordinates did not occur in that program's acquisition witnesses. The selected programs cover 3,427 of the 8,192 pulses. A fresh-vocabulary panel of 256 channels admits 73 programs covering 149 pulses. In both panels the same SOUL execution path uses an acquired program where it qualifies and its learned one-step law for other pulses. Every committed block endpoint and complete channel agrees with the native readout. The proof covers terminal updates after a supplied pulse word. An intermediate query can split that word at the requested read. [Acquisition receipt](acquisition.json) · [Exact execution and local timing](results.json)

A second acquisition from a different generated vocabulary emits 72 scoped programs over 44 words. On its 512 held channels, 913 programs cover 3,116 pushes and 912 of those uses start at coordinates absent from the respective source witnesses. Its 256 fresh-vocabulary channels also complete exactly. The two compiled portfolios occupy 22,896 and 22,992 bytes. [Second acquisition](repeat-acquisition.json) · [Second execution](repeat-results.json)

## Replay

Run within this study's directory, alongside the previous public studies. The portable source produces both exposure and qualification channels from the specified seeds. Python constructs the guarded programs and Rust executes the generated table. [Published portable WEAK archive](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
tar -xzf /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz souldex/vendor/soul-runtime
rustc --edition 2021 --crate-type rlib --crate-name soul_runtime -C opt-level=3 \
  souldex/vendor/soul-runtime/src/lib.rs -o libsoul_runtime.rlib
rustc --edition 2021 -C opt-level=3 --extern soul_runtime=libsoul_runtime.rlib \
  ../soul-full-weak/trace.rs -o trace
rustc --edition 2021 -C opt-level=3 --extern soul_runtime=libsoul_runtime.rlib \
  weave.rs -o weave
./trace 290218785 512 > discovery.csv
./weave 138700227 89014322 256 > exposure.csv
./weave 138700227 845512976 512 > held.csv
./weave 14391157 593227 256 > novel.csv
export PYTHONPATH=../soul-full-weak:../soul-composed-contacts:../soul-dynamic-hinges:../soul-lattice-execution
python3.11 -B build_fusion.py
python3.11 -B verify_scope.py
cp ../soul-full-weak/machine.rs ../soul-lattice-execution/operator.rs .
rustc --edition 2021 -C opt-level=3 fusion.rs -o fusion
./fusion
```

For the second run, use vocabulary and sequence seeds \`92153083 64210972\`, \`92153083 938450827\` and \`8346581 73423\` for exposure, held and fresh inputs.
