# COMPRESS-013 synthetic interaction and composition

The learner recovered the exact planted interaction programs on all eight positive controls. Complete archives were **20,741 bytes smaller (24.26%)** than the strongest registered whole-stream codec across those controls. On the recursive controls, depth two saved **4,750 bytes (12.82%)** over exact depth-one search. Reusing a single intermediate instruction accounted for **12 bytes** of that saving. Joint nomination saved **zero bytes** against matched order-zero nomination at either trial budget.

[Research #79](https://github.com/yochaiak/soul-research/issues/79) · [Frozen protocol](PROTOCOL.md) · [Independent pre-score approval](https://github.com/yochaiak/soul-research/issues/79#issuecomment-7952752878)

## Complete archive bytes

Each column sums four archives, each containing 2,048 rows of four i32 values. All totals include the 35-byte header and source integrity, actual descriptor and instruction bytes, and all payload frames.

| Method | Flat | Recursive | Shuffled null |
| --- | ---: | ---: | ---: |
| Literal row-major i32 | 131,212 | 131,212 | 131,212 |
| Row-major i32 + Zstandard | 48,863 | 49,455 | 49,597 |
| Lane-major i32 + Zstandard | 48,506 | 48,978 | 49,053 |
| Lane-major delta + Zstandard | 43,102 | 42,400 | 42,699 |
| Fixed split, acquisition off | 44,027 | 43,277 | 43,623 |
| Exact leaves only | 42,518 | 42,841 | 43,513 |
| Exact depth one, shared | 32,472 | 37,039 | 42,048 |
| Exact depth two, shared | **32,472** | **32,289** | **42,048** |
| Exact depth two, no sharing | 32,472 | 32,301 | 42,060 |
| Shared winner's roots with duplicate instructions | 32,472 | 32,301 | 42,060 |
| Matched order-zero shortlist, 16 or 64 per target | **32,472** | **32,289** | **42,048** |
| Joint shortlist, 16 or 64 per target | **32,472** | **32,289** | **42,048** |

The lane-delta codec was the strongest registered ordinary whole-stream control on every member. Exact depth two saved 10,630 bytes on flat, 10,111 on recursive, and 651 on shuffled against it, with four wins in each cohort. Removing acquisition restored causal first differences on the suffix and increased sizes by 11,555, 10,988, and 1,575 bytes respectively. Each comparison uses the paid archive totals.

| Exact depth-two byte ledger | Flat | Recursive | Shuffled null |
| --- | ---: | ---: | ---: |
| Header including CRC and segment sizes | 140 | 140 | 140 |
| Graph count and root selectors | 12 | 12 | 12 |
| Graph operator and operand instructions | 24 | 24 | 12 |
| A full driver frame | 10,680 | 10,680 | 10,680 |
| B full driver frame | 10,636 | 10,636 | 10,636 |
| Joint C and D prefix frame | 5,725 | 5,542 | 5,618 |
| C suffix residual frame | 2,627 | 2,627 | 7,575 |
| D suffix residual frame | 2,628 | 2,628 | 7,375 |
| **Paid total** | **32,472** | **32,289** | **42,048** |

## Structure and attribution

From the first 512 rows, both shortlist methods and exact depth-two search recovered `P = floor(A × B / 64)` for C and `previous A + B` for D on all four flat members. On all four recursive members, they recovered the same P for C and `floor(P × previous A / 64)` for D. A single paid instruction produces P for both targets. The remaining 1,536 rows use these fixed roots, with exact residuals restoring the jitter. Duplicating P adds one three-byte instruction per recursive archive and leaves all five payload frames byte-identical.

All four shuffled controls selected `A − A` for both targets. Their 651-byte gain against whole-stream delta reflects a constant-zero predictor with the split layout. The protocol did not include a fixed zero-prediction arm with identical segmentation. The null therefore shows a representational baseline effect, with no recovered relationship to the shuffled targets.

People supplied the causal leaves, three arithmetic operators, fixed scale and clipping, depth limit, fixtures, paid coding and trial budgets. The learner selected reusable instruction graphs within the 616-expression grammar using the prefix alone. The conventional ranker had the same grammar, observations, paid trial budgets and exact selection objective. Joint nomination tied it in all 12 members at both budgets. The matched learned search required 32 or 128 exact training frame encodes per member instead of 1,232 for exhaustive depth-two search. Joint nomination evaluated 379,456 surrogate pairs per member. Median ranking time was 61.18 ms versus 0.98 ms for the factorized order-zero baseline. The evaluated research code recovered a two-step program with exact replay. Released SOUL Engine execution, Engine-specific savings, and new Engine capabilities remain unmeasured.

## Exact replay and failures

The independent audit regenerated all 12 controls, decoded and canonically re-encoded all **168 archives**, checked full source equality, reconciled every ledger, and independently recomputed rank lists, paid prefix costs, bounded work and chosen graphs. Zero scored executions, restores, accounting checks or independent comparisons failed. The hypothesis that joint nomination improves compression under the registered budgets did not hold. Depth two gave zero improvement on flat and shuffled controls. During pre-score testing the appended-frame negative toy initially hit the outer size guard before reaching the intended multiple-frame rejection. A more compressible toy exercised that rejection before the freeze. The frozen suite rejected both malformed extents and appended frames.

On the local CPython receiver, primary and independent peak RSS were 32.56 and 45.80 MiB, with longest member times of 1.074 s and 0.493 s. Across all 12 members, model decode throughput was 6.76 MiB/s for the exact depth-two winner, 7.38 MiB/s for acquisition-off and 7.31 MiB/s for lane-delta Zstandard, calculated as original bytes divided by summed single-run decode time. The largest complete archive was the 32,803-byte literal control. The evidence applies to registered synthetic controls. External development, different-site and held-out data stayed closed.

[Independent receipt](receipts/synthetic-independent.json) · [Gzipped primary receipt](receipts/synthetic-primary.json.gz)

## Reproduce

Use CPython 3.11.13 and Zstandard 1.5.7. The gzipped primary receipt restores the exact bytes checked by the auditor. Its uncompressed SHA-256 is `ec3dd629f8ef66a3695553e177bd38cf916bdedfb1dc9d5fbd868ebdd0c1c167`. Local timing values vary by receiver.

```sh
cd reproductions/soul-compress-013
shasum -a 256 -c protocol.sha256
python3.11 -B -m unittest -v test_learn.py test_wire.py
python3.11 -B independent.py --self-test
frozen=a0fd2b8112df94913c844dc6118c8102c5227772
scratch="$(mktemp -d)"
python3.11 -B run.py --frozen-commit "$frozen" --scratch "$scratch/archives" \
  --receipt "$scratch/primary.json"
python3.11 -B independent.py --frozen-commit "$frozen" --scratch "$scratch/archives" \
  --primary "$scratch/primary.json" --receipt "$scratch/independent.json"
```
