# Native exact bounded overlap classification

This standard-library Rust crate evaluates the exact singleton mask from one feasible integral transportation witness. The input is complete oriented support, integer cell intervals and signed margins. The constructor refuses malformed support, inconsistent margins and infeasible witnesses. Receipt provenance, authority and revision identity belong to the caller.

The batch classifier uses one iterative SCC pass and undirected bridge classification inside each component. The directed comparator uses simple-link Lengauer–Tarjan dominators with path compression in both directions inside each relevant SCC. Both share the CSR representation, SCC implementation and fixture evidence. They also share the same iterative Dinic witness constructor for the full-workflow measurement. Batch classification takes linear graph work after witness acquisition. The simple-link directed implementation has an O((V+E) log V) worst-case bound. [Original proof and Python reference](https://github.com/yochaiak/soul-research/tree/125b66459cce7fa62b26e2b52dde917b21e21e24/reproductions/batch-overlap-identification)

## Evidence

Both classifiers agree with the published literal oracle on 2,715 receipts and 16,430 cell labels, with a supplied witness and with a newly inferred witness. Five Rust tests cover pinned cells, cycles, stale or invalid witnesses, infeasibility, integer widths and an iterative traversal of 16,384 vertices.

The benchmark uses two families, four sizes and three new seeds per family and size. It compares 15 alternating pairs per fixture. For each of the 24 fixtures, median elapsed time falls by 40.9%–58.1% in classification and by 6.2%–22.3% end to end. Across the fixture medians, the median reductions are 53.5% and 15.1%, respectively. One 22,526-cell case gives 1.877 and 4.367 ms in batch and directed classification, and 26.105 and 28.636 ms including witness acquisition. The fixture exporter uses a directed reference and cross-checks the Python batch procedure on every fixture, plus per-target search on small fixtures. The sealed counts in that exporter grade fixed values. The timed receipt contains only bounds, margins and a computed witness.

Classification timing starts with the common checked residual graph. End-to-end timing includes support validation, construction of a witness, witness verification, construction of the residual graph and classification. Timings exclude fixture text parsing and comparisons to reference outputs. They use Apple silicon, Rust 1.97.1 release mode and a network-disabled process. Raw measurements are in [native-pairs.csv](native-pairs.csv). The benchmark characterizes this receipt-only workload on the tested host.

## Replay

Download or otherwise obtain the pinned public reference directory linked above, and set `REFERENCE` to its local absolute path. Generate the deterministic data, run exact checks and optionally measure the two native paths.

```sh
cargo test --offline
cargo build --offline --release
python3 -B fixtures.py "$REFERENCE" literal > literal-receipts.txt
python3 -B fixtures.py "$REFERENCE" bench > benchmark-receipts.txt
target/release/soul_native_overlap verify < literal-receipts.txt
target/release/soul_native_overlap bench 15 < benchmark-receipts.txt > native-pairs-local.csv
python3 summarize.py native-pairs-local.csv
```

The stream starts with a receipt count. Each receipt has a label, vertex count and cell count, then its signed margins. Each cell record contains the row, column, lower and upper bounds, a feasible anchor count and an expected singleton bit. The driver also reconstructs a fresh witness from the permitted evidence. It never times inspection of the anchor in a parser or uses expected labels to compute either result.
