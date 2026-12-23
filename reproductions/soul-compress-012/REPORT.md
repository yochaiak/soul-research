# COMPRESS-012 receipt-only acquisition diagnosis

This is the first evidence for [Research #78](https://github.com/yochaiak/soul-research/issues/78). An exact replay of the two published COMPRESS-002 evaluation receipts agreed on every outcome below. It opened no held-out source data. The [finite predictive-state quotient](STATE-ALTERNATIVE.md) was later scored in the [synthetic](SYNTHETIC-REPORT.md) and [development](DEVELOPMENT-REPORT.md) phases. The [threshold partition](STATE-HYPOTHESIS.md) remains proposed and unscored.

| Published window | Attempts per arm | Inconsistent anchors | Complete-byte eligible | Acquired blocks selected |
| --- | ---: | ---: | ---: | ---: |
| January 2009 | 512 | 512 | 0 | 0 |
| April 2009 | 512 | 512 | 0 | 0 |
| July 2009 | 512 | 511 | 1 | 0 |
| October 2009 | 512 | 512 | 0 | 0 |
| Total per arm | 2,048 | 2,047 | 1 | 0 |

The Engine and direct convention produced equal proposal digests and equal selected wire digests within each window. Both used 48,153 complete bytes, the same as fixed first/second differences. Whole-stream delta plus Zstandard used 28,285 bytes and Sprintz Delta used 25,266. This replay preserves the earlier verdicts. [Original held-out result](../soul-compress-002/held-out/REPORT.md) · [Reconciled receipt](receipts/historical-refusals.json) · [Independent review](https://github.com/yochaiak/soul-research/issues/78)

## Mechanism and limitation

The authored search checks the affine and quadratic families at four fixed offsets per 64-row block. Each attempt asks for an exact fit to four consecutive values. Without exceptional or missing data, the conventional affine gate requires both consecutive second differences to vanish, and the quadratic gate requires them to agree. These are exact equalities of integers. When they fail, the codec rejects the fit before testing whether an approximate predictor's exact paid residual would be economical. The historical receiver applied the same gate to both acquisition paths. [Frozen anchor and selection code](../soul-compress-002/paid-residual/src/main.rs#L192) · [Matched arithmetic](../soul-compress-002/paid-residual/src/model.rs#L76)

The four windows and the known schedule imply 1,024 attempts per family in each arm. The published outcome arrays report counts by window and a proposal digest, so they do not identify which family or anchor supplied the single eligible case or the cost of counterfactual approximate fits. The result supports a limitation of exact anchor admission for this source and grammar. It leaves open whether approximate emissions, causal state partitions, interaction laws or a different proposal mechanism can pay.

For a causal proposed state model, share a finite model and initial state. For each step compute a deterministic prediction from the currently reconstructed state, store the exact residual in a specified integer domain, and update state using the exact restored symbol. The base case uses the serialized initial state. At each later step encoder and decoder have the same state, so adding the exact residual recovers the same symbol, and the same state update preserves equality. This is an exactness condition. An advantage still requires paying for the state, transition descriptions, model distribution, residual representation and integrity while beating the matched competitors.

## Attribution for this audit

| Required question | Historical result |
| --- | --- |
| What did SOUL discover? | No acquired representation was selected. The complete-byte selector chose a fixed mode for the one eligible model. The published trace leaves its strict cost margin unspecified. |
| What did humans supply? | Four anchor locations, fixed-size blocks, affine/quadratic families, exact admission, model/residual wire, controls and budget. |
| Net bytes attributable to SOUL | **0 B** against the matched conventional learner and **0 B** against the acquisition-off fixed ablation. |
| Result with SOUL removed | The complete archive total stayed at 48,153 B. |
| Equally informed conventional comparison | Direct arithmetic produced the same proposal and archive results. Delta plus Zstandard saved 19,868 more bytes and Sprintz Delta saved 22,887 more bytes. |
| Engine capability acquired | No new capability demonstrated by the frozen result or this audit. |

```sh
python3.11 -B reproductions/soul-compress-012/audit_refusals.py
```
