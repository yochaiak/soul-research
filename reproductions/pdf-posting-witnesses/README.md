# Exact citation reuse in grouped PDF frequency

The [pinned posting provider](../native-posting-acquisition/) already reads every matching FTS5 passage. The previous grouped reader subsequently ran an FTS statement to find the earliest matching passage in each selected witness document. The candidate derives the same passage from the verified posting vector and reads its original text through the same citation function. It also carries the document totals from the grouped admission query into each member. The read transaction, generation and SQLite source checks and ordinary fallback remain in place.

For document rank k, let P be the ordered cumulative passage counts. Each hit with one-based ordinal j sets bit P[k]+j−1. The first hit inside [P[k], P[k+1]) is therefore the same ordinal returned by the ascending row lookup within that document. The byte window drops leading bits from the previous document and rejects a first hit beyond the end of the current document. This preserves the existing witness document selection, physical page locator and citation order. The standalone verifier covers every nonempty window in 4,096 twelve-bit patterns and 38,544 sparse document/phrase checks against a literal row scan.

## Timing on fixed indexed public PDFs

The replay used the authorized read-only PubMed Central snapshot of 17,948 PDFs and 361,703 passages. Eleven randomized method orders per panel compared eight arms with identical source and held queries. All **880 ordered semantic receipts per method** matched the ordinary independent route. Timing includes SQLite opens and warm snapshot checks, method work, native provider acquisition on each applicable trial, quote reads, and materialization of every receipt. The retained research index predates partial-page columns. All arms share its archived document-level OCR reader. New mixed-page behavior is covered by the signed isolated fixture below.

| Panel | Previous native | Candidate | Candidate paired saving | Previous with citation memo | Candidate with same memo |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8 reordered | 63.81 ms | 52.18 ms | 17.21% | 42.37 ms | 34.93 ms |
| 8 overlapping | 66.76 ms | 54.51 ms | 18.82% | 58.44 ms | 48.64 ms |
| 8 lower reuse | 57.41 ms | 47.21 ms | 17.77% | 54.98 ms | 45.46 ms |
| 8 independent mixed-language | 42.70 ms | 32.36 ms | 25.31% | 40.53 ms | 29.67 ms |
| 32 varied | 190.43 ms | 139.96 ms | 27.17% | 101.25 ms | 68.08 ms |

In the eight-query overlap panel, FTS citation searches fell from 40 to zero and aggregate document scans fell from eight to one. The standalone matched-memo control memoizes an exact witness row and its excerpt within that batch. With this same conventional memo on both sides, paired savings range from 16.71% to 26.23% across the four eight-query panels. The candidate tested in Desktop lacks the experimental excerpt memo. Previous native with the memo remains faster for reordered sets and the 32-request panel. That panel is larger than the application envelope. On four independently selected disjoint requests the application policy keeps ordinary acquisition and reuses the summary. This changed the fixed-index median from 26.15 to 22.82 ms. These are fixed-index measurements. [Paired timings](paired.json)

## Protected runtime evidence

The compiled Desktop broker ran from a relocated miniature signed bundle using the production resource resolver, production sandbox launch and pinned provider. Ten grouped receipts matched ordinary execution on two generated PDFs. Both supplied readable text and one had an unreadable raster page. The broker accepted fresh and cached receipts with the correct incomplete status. A phrase on two pages cited its first physical page. Instrumentation observed one native acquisition with the correct provider and zero with a mismatched SQLite identity or an all-cached group. A separate sandbox test withheld an entire group after a same-manifest committed WAL change and saved zero answer files. [Signed worker evidence](signed-worker.json)

A second relocated signed fixture exercised full native dispatch through the usual grant, allocation and disk budget. The 20-document inline and 260-document framed cohorts preserved exact order and counts through cold fallback and warm cache. Changes to index freshness, source editing, cancellation and revocation were checked at the application boundary. This test leaves provider calls uninstrumented. A retry during low available space refused with the expected disk error. [Native authority evidence](signed-native-authority.json)

Full-size application packaging, installation and the cold and warm replay under the authentic archive grant remain open.

```sh
python3.11 -B verify.py
```
