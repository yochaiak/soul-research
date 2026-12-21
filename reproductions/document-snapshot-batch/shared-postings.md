# Sharing ordered postings inside a closed native group

The second native prototype retains ordered document postings for recurring normalized phrases inside one already-approved worker group. It checks the same index identity, stamp and generation before reuse. A detected change discards the buffer, and capacity pressure takes the ordinary read path. It leaves each plan's FTS passage union and first-tie citation procedure in place. The cache lives for one worker group and caps packed posting storage and phrase keys.

The baseline already groups eight plans in one worker. For each paired trial, both arms have equivalent prepared indexes and fresh answer-cache keys. Arithmetic equivalence and complete ordered citations agree in all 36 pairs. The native authority suite also exercised stale versions, grant revocation, cancellation, workspace replacement and forced capacity fallback. The timed environment admitted one reader. A separate real SQLite check exercised the parallel read path and generation changes, without an elapsed-time comparison.

| Synthetic source | Layout | Ordinary group | Shared postings | Paired median reduction |
| --- | --- | ---: | ---: | ---: |
| 512 documents, one passage each | Chain overlap | 118.092 ms | 116.374 ms | −0.089% |
| 512 documents, one passage each | Disjoint | 116.301 ms | 118.245 ms | −1.452% |
| 512 documents, one passage each | Reordered shared set | 119.962 ms | 119.606 ms | 0.904% |
| 768 documents, 96 passages each | Chain overlap | 160.595 ms | 154.751 ms | 3.428% |
| 768 documents, 96 passages each | Disjoint | 147.601 ms | 145.541 ms | 2.066% |
| 768 documents, 96 passages each | Reordered shared set | 218.028 ms | 180.669 ms | 17.135% |

The native elapsed time includes the broker and worker. Each cell has six alternating pairs. The deepest, most overlapping fixture eliminates 42 of 56 phrase posting reads using at most 7,936 packed bytes. It wins all six pairs. The paired gain ranges from 15.12% to 19.29%. The disjoint fixture instantiates no cache and estimates background timing variation. The 512-document panel and the weaker overlap show small or inconsistent differences. The patch runs on a local Desktop test entry. [Numeric paired results](shared-posting-pairs.json) · [Original native grouping](native.md) · [Receipt constraints in the actual renderer](renderer-receipts.md)
