# Archive-scale PDF grouping and page-level OCR

## Exact grouping

The Desktop grouping candidate admits up to 24,576 authorized PDFs. It meters the exact encoded manifest frames against a cumulative 12 MiB budget, independently in the native broker and the worker. That budget applies to frames read by the worker. The native preflight also retains source paths and grant records under its own visit and record limits. An oversized scope still verifies the grant revision and falls back to ordinary queries. A homogeneous warm index shares the source lookup and PDF cache classification across plans. The original query evaluation, citation construction, index generation checks and final grant checks remain in the measured route.

| Workload | Ordinary median | Grouped median | Ratio of medians | Matches |
| --- | ---: | ---: | ---: | ---: |
| 17,948 synthetic PDFs, native broker and worker | 5,566 ms | 854 ms | 6.52× | 40/40 receipts |
| 17,388 authenticated public PMC PDFs, worker and manifest transport | 928 ms | 287 ms | 3.23× | 40/40 receipts |

Each row uses five alternating pairs of eight uncached queries on a committed index. The native fixture used real directory grants and independently known counts. It preserved ordered citations, refused a cold group without allocating a worker cache and returned no result after cancellation. The warm grouped worker peaked at 44.75 MiB. The synthetic cold index took 7.52 s and occupied 10.57 MiB. The archive replay uses a verified snapshot with 349,578 passages. It preserved 200 ordered citation instances per arm and checked 40 distinct phrase counts against independent FTS queries. Its manifest contained 3,976,980 bytes. Warm peak worker RSS medians were 49.81 MiB for ordinary execution and 49.88 MiB for grouping. [Native timing and scope](pdf-archive-native.json) · [Public PDF worker timing and scope](pdf-archive-worker.json)

The original worker refused the archive-sized group before requesting a manifest. The candidate refused 24,577 records before requesting one and refused a stream over 12 MiB before index admission. Three native regression tests exercised stale and revoked grants, cancellation, partial coverage, inline and framed transport and complete receipt parity. The new native budget check and seven renderer tests also passed. The authentic worker replay excludes the native filesystem scan and covers 17,388 of the original 17,948 documents.

A subsequent native inventory run established and retained a current grant over all 17,948 authentic PDFs, totaling 53,687,732,490 bytes. Two separate reattachments reused that grant and matched the public acquisition records without index allocation. Native warm verification requires an ordinary cold index built under that grant. The archived worker snapshot uses separate benchmark identities. [Current native inventory](pdf-archive-native-inventory.json)

## Page-level OCR study

A separate prototype applies local OCR to pages with a raster object and no alphanumeric text layer. The original reader and prototype ran the same three-phrase query on four generated PDFs. The mixed PDF had selectable text on pages 1 and 3 and a scanned phrase on page 2. Counts changed from `[1, 0, 1]` to `[1, 1, 1]`. Only page 2 carried the OCR citation flag. Existing typed quotations reopened after an in-place index refresh, and all new quotations reopened at their recorded positions. A forged OCR flag was refused. Four ordinary and grouped native receipts matched. Revocation withheld publication. [Mixed-page replay](pdf-hybrid-page-controls.json)

The prototype remains experimental. An unreadable picture-only or blank raster page can exclude an otherwise searchable mixed document. The cumulative 24-page and 48-second limits can also exclude a fully scanned document that previously fit the native watchdog. The native Hebrew quotation fixture was excluded before quotation on both the prior runtime and the candidate. Direct OCR on both readers recognized the same four Hebrew lines. The prototype still needs a policy that retains verified typed passages with explicit partial scope, preserves legitimate longer scans, and qualifies Hebrew quotation through the native sandbox. Raster text on a page with a selectable watermark can also escape this heuristic.
