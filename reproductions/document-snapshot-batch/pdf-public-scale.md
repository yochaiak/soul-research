# PDF frequency on public documents and scans

The native Desktop test admitted an isolated copy-on-write selection of 2,048 public PubMed Central PDFs. The selection used evenly spaced positions in the ordered acquisition manifest and included 6.58 GB of logical PDF bytes. The current local worker built an authorized index with 41,444 passages and used OCR on two documents. Cold setup took 87.58 seconds. The source files and historical reference index were read only. [PubMed Central data from the National Library of Medicine](https://registry.opendata.aws/ncbi-pmc/)

Across six alternating pairs of eight uncached queries, the same warm index served both ordinary serial execution and the native atomic group. Only disposable answer receipts were cleared between arms. All 48 receipts per arm matched in answer fields, declared coverage and ordered citations. The medians were 1,928.10 ms serial and 319.93 ms grouped. These times include the native worker and grant checks. The native paired fixture does not include WebView rendering or journal persistence. [Archive selection and native timing pairs](pdf-public-scale.json)

## Searchable text and OCR

A separate current Tesseract run built a fresh index over 35 authentic public scans, independently granted as individual files. The 115 indexed passages, four uncached ordered receipt pairs and six OCR citations matched ordinary native execution. The comparison verifies semantics and authorization. [Authentic OCR results](pdf-public-ocr.json)

Synthetic tests found that the current document-level OCR policy can omit an image-only page in a PDF that has selectable text on another page. On those fixtures both native routes agreed, even though the requested phrase was visible on the omitted raster page. Desktop now states the searchable text boundary in English and Hebrew before reporting the counts. Per-page mixed text and OCR evidence requires separate provenance and verification. [Hybrid PDF controls](pdf-hybrid-scope.json)

## Larger and partial collections

A real 8,192-document selection below or at 2 MiB per PDF built a committed index with 140,818 passages and 15 OCR documents. One PDF returned the stock reader’s `data_empty` exclusion, leaving 8,191 readable documents. The original complete-coverage batch route declined the group with the typed fallback. A separate authorization of the full 17,948-document directory reached the explicit 8,192-document limit and allocated no worker cache.

### Final 8,192-document replay

The final native candidate indexed the same selection with **8,192 readable documents** and 140,823 passages in 262.68 seconds. It matched 32 ordered receipts per arm and 146 ordered citations across four paired repeats. Eight warm queries fell from 5,628.15 ms serial to 895.76 ms grouped at the median. The median within-pair ratio was 6.32×. The fixture measured readable coverage at runtime because independently rebuilt OCR indexes can differ. The synthetic packaged tests separately qualify grouped partial coverage. The native interval excludes cold setup, the journal and WebView.

The partial-coverage candidate keeps the same warm snapshot, source, epoch and grant checks. When a committed index records explicit exclusions it preserves the ordinary readable denominator, exclusion warnings and citations. In the verified four-document controls, the candidate preserved the single readable document and all exclusions in both fresh and cached outputs. Missing or stale snapshot markers, no-readable-text collections, mismatching cached receipts and revoked access stayed ineligible. [Committed exclusion controls](pdf-committed-exclusions.json)

Both ordinary and grouped PDF frequency reuse a cached receipt only on the same current SQLite generation. In the authority fixture, replacing the index with a separately built snapshot under the same ordered manifest forced a recomputation, then restored warm reuse. A durable WAL change also invalidated the old result even though the main file identity stayed fixed. The generation proof is stored in the private cache. [Generation and ordinary fallback controls](pdf-frequency-generation.json)

Two isolated ad-hoc signed macOS WKWebView launches exercised a synthetic partial selection with four readable PDFs and one explicit blank exclusion. Cold English fell back to two ordinary queries. Warm Hebrew used one group with a fresh query. Both showed localized partial coverage, explained the searchable text boundary and matched standalone counts and ordered citations. Restart restored the partial results. Late revocation and early cancellation withheld the receipt. A separate renderer check at 8,193 PDFs verifies that authorized, explicit count questions above the grouping limit still use ordered ordinary queries and a final grant check. [Packaged functional evidence](pdf-partial-webview.json)
