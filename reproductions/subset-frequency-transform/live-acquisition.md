# Exact live projection and citations on public PMC postings

A read-only local replay opened the existing index of 17,948 public PDF documents under its acquisition lock. It compared ordered batches of four or eight already-ready frequency requests, plus one longer 32-request fixed-snapshot case. Every arm opened the same read-only SQLite scope. One reader was used in each arm. The timing includes snapshot checks, live FTS acquisition and decoding, posting materialization, any Python-to-Rust process work, ordinary first-passage citation construction and assembly of the full receipt. The corpus index was already built. Desktop UI, native authorization calls, worker lifecycle and answer-cache processing are outside this measured boundary.

All 252 group executions across six arms, six rotated repeats and seven panels agreed on the entire stock frequency receipt, including actual citation objects in order, matching passage totals, per-phrase histograms, document totals and citation references. A private WAL check confirmed that a concurrent change was rejected even when the source stamp stayed unchanged. Only anonymous dimensions, effect sizes and phase timings were exported.

| Requests | Best conventional Python grouping | Rust complete passage transform | Rust document transform and exact SQL OR | Paired gain of best Rust method |
| --- | ---: | ---: | ---: | ---: |
| 4 reordered | 114.104 ms | 145.004 ms | 74.423 ms | 34.83%, 6/6 |
| 4 overlapping | 148.305 ms | 176.417 ms | 114.909 ms | 20.75%, 5/6 |
| 4 lower reuse | 84.789 ms | 178.249 ms | 80.804 ms | 6.18%, 5/6 |
| 8 reordered | 199.252 ms | 176.521 ms | 106.651 ms | 46.56%, 6/6 |
| 8 overlapping | 272.016 ms | 205.922 ms | 195.344 ms | 28.09%, 6/6 |
| 8 lower reuse | 144.574 ms | 187.483 ms | 115.749 ms | 20.27%, 6/6 |
| 32 distinct, fixed snapshot | 922.466 ms | 373.776 ms | 617.033 ms | 59.46%, 6/6, packed Rust |

The grouped Python controls preserve original ordered document postings. The stronger one also reuses exact SQLite OR counts across permutations while retaining the original witness order of each plan. The document-only Rust path shares document postings and obtains matching passage counts from that same exact SQL OR operation. It compares the projected document count with the SQL document count before returning each receipt. Complete passage materialization loses in all measured four-plan layouts and in eight plans with lower reuse. At 32 distinct requests, it amortizes repeated SQL unions and saves about 60% of elapsed time. Full-posting Rust bitplanes are effectively tied with the full transform there, at a separate median of 373.707 ms. The last row reports the bitplane comparison's paired gain because that arm's absolute median is slightly lower. This is evidence for where posting reuse pays, alongside a ceiling on the benefit attributable to the new transform alone.

In the 32-plan full-transform replay, complete acquisition takes about 132 ms, process transfer and projection about 21 ms and ordinary citation and receipt construction about 217 ms. The Rust numeric kernel is below 1 ms inside the process interval. The 32-request sequence models reuse over a fixed snapshot and exceeds the earlier eight-plan Desktop prototype. The 4-overlap hybrid has one unusually slow pair. The recorded paired range preserves this result. The directly measured application-facing opportunity is therefore narrower than the numeric projection benchmark, and retaining the exact original receipt semantics remains part of the live path.

## Matched document-only control

A follow-up holds posting acquisition, serialization, exact SQL passage unions and citations fixed. It changes only the Rust document representation from the exact subset transform to packed bitplanes. Six rotated comparisons per panel agree with the stock ordered receipt in all 54 measured group executions.

| Eight ready requests | Grouped Python with exact union reuse | Document-only packed Rust | Document-only transform |
| --- | ---: | ---: | ---: |
| Reordered shared set | 198.770 ms | 103.722 ms | 104.397 ms |
| Distinct overlapping | 271.031 ms | 195.166 ms | 196.031 ms |
| Lower reuse | 146.394 ms | 117.527 ms | 115.277 ms |

The two native representations are within 2.5% by the paired metric in every panel. Both preserve exact order and coverage. The strongest evidence favors sharing posting work and moving document projection into a compact native representation. The subset transform's value at the full live boundary is comparable to packed bitplanes under matched acquisition. [Numeric pairs for the matched control](live-document-only-pairs.json)
