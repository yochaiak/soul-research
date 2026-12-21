# Exact ASCII normalization on public PDF frequency queries

The text worker used to pass ASCII tokens through Unicode normalization and regular expression filters during FTS search and citation placement. For ASCII strings, NFKC and NFD are identity operations, the two mark filters remove no characters, and lowercase equals case folding. The Desktop candidate detects ASCII and lowercases it directly. For non-ASCII input it applies the original normalization, case folding and mark filters. The search index and citation format keep their existing semantics.

The confirmation compared complete receipts on a read-only SQLite snapshot containing 17,948 public PubMed Central PDF documents. Each variant acquired the same snapshot and performed live phrase lookup, exact counts and ordinary citation construction. The order alternated in each panel. Index construction, native grant checks, worker launch, WebView and journaling fall outside these timings. The two Rust comparison panels use the same research projection in both arms, with only text normalization changed.

| 12 paired replays per panel | Before median | After median | Median within-pair saving | Candidate wins |
| --- | ---: | ---: | ---: | ---: |
| 4 overlapping requests, ordinary | 177.81 ms | 168.83 ms | 5.36% | 12/12 |
| 8 reordered requests, ordinary | 433.49 ms | 411.57 ms | 5.92% | 12/12 |
| 8 overlapping requests, ordinary | 356.34 ms | 340.83 ms | 4.11% | 12/12 |
| 8 lower-reuse requests, ordinary | 166.17 ms | 156.57 ms | 5.66% | 12/12 |
| 8 held requests with mixed search terms, ordinary | 129.39 ms | 121.16 ms | 8.78% | 10/12 |
| 8 overlapping requests, Rust document projection | 197.85 ms | 181.90 ms | 7.56% | 12/12 |
| 32 distinct requests, Rust full posting projection | 365.91 ms | 286.87 ms | 21.47% | 11/12 |

All 912 ordered receipts per arm agreed, including hit counts, coverage, source references and citation text and locations. An initial 48-pair pilot agreed on 544 receipts per arm. The 32-request confirmation spends a median 212.03 ms on receipt and citation construction before the change and 134.30 ms after it. The larger effect is a property of that research projection workload. This is a constant-factor engineering improvement.

An additional 1,162 folding inputs compare both old and new functions, including every ASCII character inside a string, Hebrew and Arabic marks, composed and decomposed accents, and generated mixed Unicode strings. Forty focused Desktop regressions passed, including real worker document counts and bilingual PDF queries. Two optional publication-date tests require external PDF fixtures and were skipped. The paired log contains timing and workload dimensions. [Confirmation timings](exact-text-normalization-pairs.json)
