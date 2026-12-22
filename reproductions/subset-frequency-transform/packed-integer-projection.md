# Exact projection with packed integer incidence sets

An exact batch of document-frequency requests needs the population of each phrase, the histogram by number of matching phrases, and a consistent citation for each phrase. The stock receipt prefers a document with the most requested phrases. Ties use the order in which the first matching posting list introduces each document.

The prototype enumerates each distinct phrase in one pinned SQLite snapshot, assigning one bit to each document rank. Addition with carry across a short vector of these bitsets computes the number of phrases matched by every document in parallel. Intersecting the bitsets for each exact cardinality with each phrase gives the entire conditional frequency table. Citation selection finds the highest nonempty cardinality for that phrase, checks the ordered posting lists for the first intersection, then takes the least rank in it. This reproduces the original insertion order as long as each source posting list is strictly increasing in rank. The packer checks that condition and the independent replays include sparse IDs, absent phrases, duplicates and reversed order.

One variant retains exact SQLite OR passage counts. Another uses the original 64-bit row layout to assign each occurrence a bounded passage ordinal. It can build both document and passage sets from the same exact FTS rows. An OR of passage sets then gives the exact passage union. The latter does more initial work on broad phrases that will be used only once. Both share conditional counts across reordered phrase sets while deriving witnesses in the request's original order. An optional snapshot-local cache retains exact lookup and citation output for repeated `(phrase, document)` witnesses. Per-snapshot pinning rejects an index change before return.

The comparison uses an already built SQLite index of 17,948 public PubMed Central PDFs. The recorded boundary includes acquiring the fixed snapshot, reading live FTS postings, any compiled-process transfer, verification, ordered citations and construction of the entire receipt. All alternatives use one reader. Native grant checks, indexing, WebView and deployment fall outside these timings. Matched controls include the current ordinary worker, conventional ordered posting and SQLite OR reuse, and the earlier compiled projections. Both the conventional and compiled controls were also given the same witness cache.

| Requests | Best previous median | Best packed median | Median paired saving | Packed wins |
| --- | ---: | ---: | ---: | ---: |
| 8 reordered | 60.45 ms | 57.80 ms | 6.40% | 8/9 |
| 8 overlapping | 169.26 ms | 146.16 ms | 13.51% | 9/9 |
| 8 lower reuse | 100.76 ms | 102.29 ms | −1.18% | 3/9 |
| 32 distinct request sets sharing phrases | 205.64 ms | 172.59 ms | 14.49% | 7/9 |
| 8 held mixed-language and multiterm | 53.53 ms | 43.84 ms | 17.50% | 9/9 |
| 4 held disjoint sets | 27.16 ms | 30.48 ms | −10.47% | 1/9 |

All nine methods returned the same 612 ordered receipts per method across six panels with nine runs in shuffled method order. The 32-request panel exceeds Desktop's eight-plan envelope. The strongest previous comparison there includes both the compiled full passage projection and the same exact witness reuse. The 14.49% paired saving includes the FTS acquisition and citation work. The losses on lower reuse and disjoint sets rule out replacing the ordinary path unconditionally. The benchmark selects the best observed path per panel after measurement and does not yet evaluate a live admission policy.

Run `python3.11 -B packed-check.py` for a standalone verification against explicit ordered postings. It covers 2,380 projection and citation-order cases and 256 passage-union cases. The paired records preserve every workload, method and timing. [Confirmation pairs](packed-integer-pairs.json)

## Prospective routing pilot

A follow-up chose a projection before seeing timings on six new panels. Reordered identical sets selected the document projection. Otherwise, a mean of at least 2.5 canonical request occurrences per phrase selected the passage projection. Disjoint sets selected ordinary execution, and other batches used the existing compiled comparator. All 308 ordered receipts per method matched. The rule improved three panels and lost three against the compiled document projection with the same witness cache. In particular it selected passage packing for a narrow overlapping workload and lost all seven pairs. It also selected ordinary execution for a disjoint workload where the compiled path won. Phrase reuse frequency alone leaves important costs unresolved. These exploratory timings coincided with a change in host disk headroom. The policy remains experimental. [Prospective pairs](packed-policy-pairs.json)
