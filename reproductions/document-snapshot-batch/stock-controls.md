# Existing Desktop controls for grouped work

## Worksheet counts

When Desktop compiles a request to count rows in each worksheet, all per-sheet plans are known before execution. A private synthetic fixture used one real authorized workbook with two, four or eight sheets. It tested ordinary count statements through the stock native broker, equivalent aggregates in one tagged ordered `UNION ALL`, and the stock overview that directly reports record totals for unfiltered tables.

| Worksheets | Separate SQL, first / replay | Tagged union, first / replay | Stock overview, first / replay |
| ---: | ---: | ---: | ---: |
| 2 | 444.00 / 278.05 ms | 321.38 / 163.43 ms | 248.53 / 48.72 ms |
| 4 | 691.71 / 507.80 ms | 338.77 / 169.56 ms | 258.14 / 50.36 ms |
| 8 | 1,211.57 / 967.03 ms | 346.82 / 169.99 ms | 270.82 / 49.45 ms |

Six rotated trials per method at each width produced 54 independent native sessions and 108 timed turns. Timings include initial and final grant checks, any required inspection, queries and exact count verification. All counts match an independent fixture oracle. Separate and fused SQL also passed six filtered and stale-source controls, including an exact zero. Filtered timings were outside this panel. The tagged union preserves ordered values and source denominators. It produces a single receipt, so preservation of per-worksheet checkpoints, retry and renderer evidence remains to be qualified. The stock overview is the faster conventional baseline for this narrow unfiltered task. [Paired measurements](workbook-pairs.json)

## Scope-validation cost on a large collection

On the existing 17,948-document local public PMC corpus, the stock Rust file-inventory operation returned the exact document count and total size in all nine repetitions against an independent directory census. Inventory with both native scope scans took a median 996 ms. The ordinary following grant-list recheck took a median 495 ms. The median for the paired round trip was 1,490 ms. The inventory computes entirely from file metadata. This measures the native portion through a headless QA driver. The full source checks are part of the current publication contract. [Numeric inventory baseline](inventory-pairs.json)
