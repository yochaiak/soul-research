# SOUL acquires a two-stage WEAK motion procedure

SOUL reads a legal pulse, the two resident values and the step index before each action, and the observed resident changes after it. It discovers which raw quantities define the input to the first contact law. The result becomes an available feature for acquisition of the second contact. SOUL discovers the second projection from this expanded feature space and applies the same acquired hinge program in both stages.

The supplied machinery is linear projection, exact arithmetic, affine hinges and a data interface exposing the pre-action channel and resident changes. Each distinct equal-response group proposes a direction when its exact differences span a subspace of codimension one. Two groups must support the primitive normal. The procedure checks consistency with every acquired observation and uses collinear runs to determine the hinge program. Equal responses can have several causes, so the normal and hinge tests initially give hypotheses. The independent exact scope check authorizes their use on the pinned WEAK law.

## Acquired form and scope

For the first projection, SOUL finds coefficients `(17179869184, -1, 0, 0)` on the raw pulse, first resident, second resident and step index. The first projected value enters a signed seven-region hinge program. The expanded feature list appends the result of that program. SOUL infers coefficients `(17179869184, 0, -1, 0, -1)` for the second projection. The previously acquired program satisfies the observed second-contact responses with that projection. No second hinge table is constructed.

An independent check uses the published source's fixed-point drive, carrier and contact equations. Exact endpoints around the union of acquired and declared knots verify the full signed quarter grid of 274,877,906,945 points. Within each interval both expressions are affine. The source restricts each motion to the prior carrier/resident hull, keeping both contact inputs in the checked range. These qualifications cover the two resident changes of a legal `Context` push and all motion-only signed prefixes. The ledger and event flags are separate observables.

## Standalone results

Two independent source streams acquire the first stage after 320 and 256 pushes. They acquire the complete composed program after 1,792 and 1,408 shared pushes. The exact chain then replays 1,024 held channels from their zero state and evaluates 49,152 legal forked pushes from separate prefixes. All 131,072 resident changes agree with the exact native readings. The forks run every legal pulse at each selected prefix.

The integer-lattice compiler qualifies the learned program and emits the shared seven-cell contact table and two learned coordinate vectors. The compiled chain occupies 456 bytes of table, header and coordinate data on arm64. It independently verified all 131,072 contact outputs across the two replays and enforced grid, scope and domain refusals. The receipt reports warm device-local latency for both contacts together with their coordinate projections and checks. The timing excludes acquisition and verification setup. [Acquisition receipt](results.json) · [Second acquisition receipt](repeat-results.json) · [Compiled receipt](compiled-results.json) · [Second compiled receipt](repeat-compiled-results.json)

## Replay

Use a temporary directory with the files from this study, `soul.py` from the sibling dynamic-hinge study, and the sibling lattice compiler. The trace uses the vendored public portable WEAK source. [Desktop source and verification files](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
tar -xzf /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz souldex/vendor/soul-runtime
rustc --edition 2021 --crate-type rlib --crate-name soul_runtime -C opt-level=3 \
  souldex/vendor/soul-runtime/src/lib.rs -o libsoul_runtime.rlib
rustc --edition 2021 -C opt-level=3 --extern soul_runtime=libsoul_runtime.rlib \
  trace.rs -o trace
./trace 290218785 512 > discovery.csv
./trace 22401217 512 > holdout.csv
./trace 240402 48 fork > legal-forks.csv
PYTHONPATH=/path/to/soul-dynamic-hinges python3.11 -B verify_chain.py
PYTHONPATH=/path/to/soul-dynamic-hinges:/path/to/soul-lattice-execution \
  python3.11 -B build_compiled.py
cp /path/to/soul-lattice-execution/operator.rs .
rustc --edition 2021 -C opt-level=3 verify_compiled.rs -o compiled-chain
./compiled-chain
```

Use seeds `918273645`, `728398237` and `9327111` for the second acquisition, held histories and forks. Each run constructs its own learned table.
