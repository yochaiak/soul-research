# Computing exact subset frequencies from complete postings

A document query requests an ordered set of phrases. Its receipt includes the histogram of the number of different requested phrases found in each document, the per-phrase rows of that histogram, the number of matching passages, and ordered witnesses. These quantities depend on both document and passage incidence. The input to this experiment is complete, previously authorized ordered document postings and complete passage postings from one fixed snapshot. A separate worker remains responsible for selecting the first passage and constructing each citation from that witness.

## A histogram for every query subset

Let `f(G)` count documents whose membership among the observed phrases is exactly `G`. For a query set `S`, the coefficient of `z^k` in `P(S,z) = ∑_G f(G) z^|G∩S|` is its exact histogram bin `H_S(k)`. Store each `f(G)` as a constant polynomial. For one phrase, pair cells `p,q` differing only in whether a document shape contains that phrase. The query that omits the phrase receives `p+q`, and the query that includes it receives `p+zq`. Iterating over the phrase coordinates computes all exact `P(S,z)`. With `m` phrases the coefficient work is `O(m² 2^m)` and the table occupies `O(m 2^m)` counters. The benchmark caps the vocabulary at 12 observed phrases.

For a phrase `i` inside `S`, let `W_i(k)` count documents with phrase `i` in histogram bin `k`. Removing `i` moves those documents down one bin and leaves the rest fixed. Therefore `H_(S−i)(k) = H_S(k) − W_i(k) + W_i(k+1)`. Starting from `W_i(0)=0`, a forward pass reconstructs the per-phrase row using only two saved histograms. All phrase rows for one `k`-phrase request take `O(k²)` counter work. The ordinary sum of each row recovers that phrase's total. For the matching-passage total, a scalar subset-sum transform over passage membership returns the number of passages entirely contained in the **complement** of `S`. Subtract that number from all passages. Document membership alone lacks this information.

A phrase's largest occupied **per-phrase** bin determines the highest eligible degree of its witness. Among eligible documents, the first global visit through the request-ordered postings wins. Revisiting a document cannot precede its first visit. This restores the original tie behavior even when numeric results are shared across permutations. A test reverses two overlapping postings and changes the winning document while preserving the histogram.

## Comparators and verification

All four methods use the same complete postings, bounded numeric subset memo, and witness procedure. The ordered requests in the timed panels have distinct subsets. The packed control builds exact per-phrase bitplanes and uses bitwise degree arithmetic and popcount for each new request. It computes passage unions with bitwise OR. The sparse control counts only the realized document and passage membership shapes and projects those counts per request. The full transform materializes every subset once. The adaptive control charges its own selection cost and chooses between sparse and full materialization by counting expected loop visits for the known request sets and observed shape distribution. This work score supplies neither a timing guarantee nor an optimality bound. A separate direct oracle walks every document and passage and reconstructs insertion ranks before benchmarking. The executable tests 3,840 exhaustive coefficient cases and every benchmark receipt against its independent oracle. The real fixture preparation additionally compares 12 independently chosen plans with the ordinary Desktop FTS worker, including archived numeric counts and the actual ordered citation objects held in memory.

The timed region includes incidence materialization, representation construction, receipt projection and ordered witness choice. The CSV contains elapsed time, preparation time and method-specific retained numeric payload. Shared postings, transient work, query and response objects, and the OS allocator are outside that payload metric. Source grants, FTS acquisition, worker lifecycle and citation production are outside the Rust timing. Reading and decoding all twelve terms on the real snapshot took a separate 107.87 ms for passage postings and 22.09 ms for ordered document postings. The experiment reads the existing 17,948-PDF public PMC snapshot with 361,703 passages under its shared acquisition lock and verifies the snapshot is unchanged. The synthetic fixtures are standalone.

Run on a Unix host with Rust and Python 3.11+ from this directory. The synthetic generator writes the trial binary inputs to a fresh working directory.

```sh
rustc --edition=2024 --test -D warnings bench.rs -o projection-test
./projection-test
rustc --edition=2024 -C opt-level=3 -D warnings bench.rs -o projection-bench
python3.11 -B fixtures.py /path/to/fixtures
./projection-bench /path/to/fixtures/irregular-128.bin 16
```

To add the real panel, pass `--bench` with the existing authorized benchmark directory and `--repo` with the local Desktop source checkout. The fixture inputs contain local posting ordinals and are intended for local replay. The published timing tables are aggregate measurements.

A separate live replay pays for reading and decoding the postings, the Python-to-Rust boundary and the ordinary citation construction. The strongest measured eight-request path keeps exact SQL passage unions and transfers only document postings. [Live SQLite-to-receipt results](live-acquisition.md) · [Anonymous numeric pairs](live-pairs.json)

## Results on three different incidence patterns

Two runs each used 16 balanced trial orders per panel. Each cell below shows the first run's median elapsed time in milliseconds. The two CSVs record all 1,920 arm runs. The compiled transform's break-even depends on the number of distinct requests and the realized shapes.

| Input | Requests | Packed bitplanes | Sparse atoms | Full transform | Adaptive |
| --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic, 23 document atoms | 8 | 1.962 | **0.506** | 0.598 | 0.510 |
| Synthetic, 23 document atoms | 128 | 6.324 | **1.152** | 1.214 | 1.156 |
| Synthetic, 4,065 document atoms | 32 | 3.103 | 0.919 | **0.602** | 0.617 |
| Synthetic, 4,065 document atoms | 256 | 10.817 | 3.864 | **0.937** | 0.943 |
| Public PMC, 1,011 document atoms | 8 | 1.098 | **0.715** | 0.776 | 0.722 |
| Public PMC, 1,011 document atoms | 32 | 2.031 | 0.836 | **0.781** | 0.786 |
| Public PMC, 1,011 document atoms | 256 | 8.845 | 1.967 | **0.907** | 0.911 |

For 256 held requests on the real postings, the sparse comparator takes 1.967–1.988 ms and the transform takes 0.907–0.908 ms, including preparation. With eight requests, the conventional sparse method is faster. The model-based selector reduces the sum of medians across the 15 equally weighted panels by 1.3%–3.0% against the fastest fixed representation. On individual panels it can choose slower than the fastest measured arm. Its advantage depends on the panel mix. Preparing the actual FTS evidence costs more than these computational kernels. Larger request sequences model reuse under an immutable posting snapshot beyond the eight-plan native test group. [First run](pairs-final-first.csv) · [Second run](pairs-final-repeat.csv) · [Separate acquisition measurements](acquisition.json)
