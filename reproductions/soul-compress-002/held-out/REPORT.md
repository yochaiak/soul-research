# COMPRESS-002 temporal held-out result

The evaluated cohort contains 65,536 bytes of typed household voltage across four 4,096-minute windows in 2009. The Engine used 48,153 complete archive bytes, a **26.52% reduction** from raw. It ties matched conventional acquisition and the fixed first/second difference ablation.

- **Absolute storage** passed the preregistered 1% numerical target. The limit was 64,880 archive bytes, and none of the four Engine archives expanded its input.
- **Paid acquisition** failed. Of 2,048 exact anchor fits, 2,047 were rejected as inconsistent. The one eligible July model lost to fixed differencing. The selected modes were 247 first-difference blocks and nine second-difference blocks, with zero acquired selections.
- **Competition** failed. Sprintz Delta used 25,266 bytes. The Engine used 90.58% more bytes than Sprintz Delta and 70.24% more than whole-stream first differences plus Zstandard. The Engine-specific byte advantage relative to matched conventional acquisition was zero.

| Held-out window | Engine, matched conventional and fixed first/second difference | Delta + Zstandard | Delta² + Zstandard | Sprintz Delta | Sprintz XFF/FIRE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2009-01-15 | 12,241 | 7,298 | 7,592 | 6,484 | 6,484 |
| 2009-04-15 | 11,942 | 6,906 | 7,194 | 6,207 | 6,207 |
| 2009-07-15 | 11,833 | 6,905 | 7,253 | 6,190 | 6,191 |
| 2009-10-15 | 12,137 | 7,176 | 7,522 | 6,385 | 6,387 |
| **Total** | **48,153** | **28,285** | **29,561** | **25,266** | **25,269** |

All totals count complete standalone archives and the registered integrity charge. The remaining aggregate arms were literal RPR1 at 66,352 bytes, fixed first difference RPR1 at 48,169 bytes, direct Zstandard at 32,274 bytes, and integrity-normalized raw at 65,552 bytes. The raw storage threshold uses the 65,536 bytes of typed input. Sprintz Delta was the strongest fixed comparator across the entire cohort.

## Freeze, admission and verification

The [frozen protocol](../HELD-OUT-PROTOCOL.md) has SHA-256 `8c72ceae869faa69002a728669d98015275b768b80d97b4e3e391783413e0284`. The [independent pre-exposure approval](review.md) identifies evaluator commit `d3e71e7e6c93a0eaf6abcdbee6b8543d1eecbed5` and was committed before first access in `f7927afbcf5062ffc89ea467b21675d5d4ef2c8c`. The approval file is frozen and names the evaluator commit by an earlier number. The initial receiver attempt failed during the Git history fetch. Both source-opening steps were skipped. A separately reviewed checkout-only change corrected that setup failure with the protocol digest and study code preserved.

Two fresh native Linux x86-64 jobs reconstructed all four registered windows and restored all 44 panel-method combinations byte-for-byte. They agreed on input membership, input and archive digests, and the matched Engine and conventional proposal traces. The receipt audit independently recomputed codec costs, the separate verdicts and the native run budgets without reading raw held data. The successful jobs reported no source, admission, restoration, budget or replay failures and no missing-voltage sentinels. Both passed 30 synthetic Sprintz control round trips before opening the windows.

The [primary custody receipt](receipts/primary/custody.json) and [replay custody receipt](receipts/replay/custody.json) record window sizes and membership digests. The [primary](receipts/primary/evaluation.json) and [replay](receipts/replay/evaluation.json) evaluation receipts contain each archive count, fit outcome and timing. The [cross-receiver result](receipts/verification.json) qualifies both receipts together. The largest shared combined RSS bound was 53,231,616 bytes and the longest measured shared or specialist repetition was 9.607 ms. The primary Engine median decode and verification times across the four 16 KiB windows ranged from 1.210 to 1.612 ms including process startup. The specialist runner caps its codec child address space at 64 MiB. The two jobs used different processor models, and timing remains scoped to the recorded receiver and command.

This evaluates temporal transfer within one household. The different-site cohort remains closed. The numerical 1% storage result is attributable to fixed differencing on these panels.

## Audit the receipts

```sh
cd reproductions/soul-compress-002/held-out
shasum -a 256 -c protocol.sha256
shasum -a 256 -c review.sha256
python3 -B verify_receivers.py receipts/primary receipts/replay \
  --output /tmp/soul-held-out-verification.json
cmp receipts/verification.json /tmp/soul-held-out-verification.json
```
