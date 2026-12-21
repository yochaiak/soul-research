# Exact warm PDF frequency groups in the native sandbox

The native QA route evaluated eight already approved frequency plans for each homogeneous local PDF scope. For a fresh receipt, it requires the complete index matching the granted source revision and current OCR policy. A cold or stale index sends the work back to ordinary per-query indexing. The test uses the original PDF worker sandbox, native source and workspace checks, and the stock ordered citation constructor.

The authority test matched independent document and passage counts and complete stock receipts on 20 inline and 260 streamed three-page PDFs, including page locations and ordered excerpt references. An edited PDF made the old revision invalid, and a group on its new revision remained ineligible until an ordinary one-document refresh. Late source replacement, cancellation and revocation each prevented batch return. Cached complete identical answers preserve the stock receipt behavior.

Each row summarizes four rotated comparisons. The fixtures have text layers. All 64 timed native executions matched the full semantic receipts and ordered citations.

| Synthetic PDF scope | Layout of eight queries | Serial native median | Original group median | Canonical scalar median | Canonical packed median |
| --- | --- | ---: | ---: | ---: | ---: |
| 64 documents, eight pages each | Same phrase set in different orders | 668.459 ms | 90.916 ms | 89.653 ms | 92.338 ms |
| 64 documents, eight pages each | Distinct overlapping phrase sets | 667.375 ms | 90.973 ms | 90.084 ms | 92.285 ms |
| 384 documents, twelve pages each | Same phrase set in different orders | 821.644 ms | 114.377 ms | 114.611 ms | 114.064 ms |
| 384 documents, twelve pages each | Distinct overlapping phrase sets | 845.890 ms | 110.085 ms | 117.356 ms | 116.273 ms |

Warm timing includes the native broker, authority and workspace checks, worker sandbox launch, exact counts, excerpt construction, and result return. Equivalent workspaces were each prepared through the stock native PDF route before measurement. These stock setup runs took 184–474 ms for 64 documents and 516–554 ms for 384, measured separately. The repeated terms remain uncached as full answers during timing.

Grouping produced the large elapsed improvement. Against the stronger canonical scalar arm, the median paired changes from packing range from a 2.848% loss to a 1.319% gain. Canonical reuse removed seven FTS union count reads in the reordered cases, with only a small observed impact on the warm group elapsed time. The largest distinct-overlap case favored the original group. The measured boundary is the native QA route on synthetic warm text-layer PDFs. Scanned OCR-heavy documents, the full public PMC index, and a normal renderer command remain separate.
