# COMPRESS-012 development Voltage result

Every search arm and the fitted single-state control selected the same predictor, a **−50 mV increment** from the preceding restored word, and produced the same **6,562-byte** archive. That was **10 bytes larger** than split acquisition-off and **66 bytes larger** than the strongest whole-stream comparator. The conditional and order-zero rankings tied at both budgets. This is a negative paid-acquisition result on the registered development panel.

## Complete archive and eligibility

| Comparison | Complete bytes | Verified result |
| --- | ---: | --- |
| Whole-stream ZigZag delta + Zstandard | **6,496** | Exact |
| Split acquisition-off | 6,552 | Exact |
| Conditional and order-zero, 16 and 64 trials; exhaustive; fitted single-state | 6,562 each | Exact |
| Sprintz Delta, two u16 lanes | 6,624 | Exact, byte-only qualified |
| Whole-stream modular i32 delta + Zstandard | 7,513 | Exact |
| Whole-stream raw i32 + Zstandard | 8,607 | Exact |
| Standalone literal i32 | 16,409 | Exact |
| Fitted last-sign and all-history controls | — | Refused under minimum prefix support |

The fitted archive pays **25 header + 3 model + 1,735 prefix + 4,799 suffix = 6,562 bytes**. Its model bytes are the state count, suffix start state, and signed increment. The self-loop needs no bits. Acquisition-off pays 25 header, 1,735 prefix and 4,792 suffix bytes. The model adds three bytes and increases the paid suffix by seven. Its training proxy was 1,733 bytes compared with the 1,735-byte fixed prefix frame. Selection used only the prefix, and the archive paid the registered fixed prefix and the actual suffix. The strongest whole-stream archive paid 25 header and 6,471 frame bytes. Sprintz paid four layout bytes, eight native header bytes, 6,608 native payload bytes and four source CRC bytes. DLZ1 paid four mode bytes, 7,505 frame bytes and four source CRC bytes.

Per search arm, 21 of the 152 partitions met prefix support. Accepted counts for one through six states were **1, 2, 10, 8, 0, 0**. The 16-trial arms each evaluated 16 exact admitted descriptions. The 64-trial and exhaustive arms each evaluated all 21. Last-sign prefix counts **[527, 7, 490]** and the full nine-history counts **[282, 5, 239, 2, 1, 5, 243, 1, 246]** triggered the preregistered eight-observation minimum. Those two direct controls have no serialized archive. The best supported multi-state candidate cost 1,737 training bytes, four above the selected model. Its suffix was outside the scoring rule, so the result does not determine every alternative's suffix economics.

## Scientific attribution

| Required attribution | Development result |
| --- | --- |
| Discovered structure | One pooled state and one fitted increment of −50 mV. The state self-loop was used for all 3,072 suffix predictions. |
| Human-supplied structure | Two-sign causal histories, 152 right-congruent candidate partitions, minimum support, median estimator, exact residual wire, split, rank formulas and budgets. |
| Paid byte effect | Acquisition cost ten extra bytes versus the no-acquisition split. Conditional ordering saved zero bytes versus the equally informed order-zero ranker at both budgets. |
| Acquisition removed | The exact archive used 6,552 bytes. |
| Conventional comparison | The strongest measured whole-stream baseline used 6,496 bytes. Both matched orderings and exhaustive selection produced the same 6,562-byte learned wire. |
| Engine capability | No released Engine ran. This measured prototype provides no new Engine capability claim. |

The exact archive is 62 bytes smaller than the registered Sprintz comparator and 951 smaller than modular delta plus Zstandard, while the **strongest measured comparator is ZigZag delta plus Zstandard at 6,496 bytes**. These results concern the one previously used development panel. The [separately frozen synthetic stage](SYNTHETIC-REPORT.md) found the planted three-state law. This panel did not reproduce that paid improvement.

Single-run fit, rank and paid selection together took 27.26/22.10 ms for conditional/order-zero at 16 trials and 29.06/23.96 ms at the 64-trial allowance. Direct exhaustive paid selection, including the common fitting, took 13.61 ms. These are local one-run CPython timings. Sprintz evidence measures bytes only. The primary receiver peaked at 30,572,544 bytes RSS and elapsed 1.203 seconds including qualification. Independent peak RSS was 35,340,288 bytes.

## Independent replay and failure log

A separate projection recovered original rows 1–4,096, from 2006-12-16 17:24 to 2006-12-19 13:39, with contiguous minutes and zero missing Voltage values. Timestamps serve membership verification exclusively. Independent replay verified all **10 PSD1 archives and two additional whole-stream comparator archives**, complete byte counts, exact source restoration, 15 prior Sprintz qualification receipts and every prefix model, ranking and trial cost. The two fixed-control support refusals and 131 refused candidates per search arm are preserved. There were zero execution, restoration, qualification or independent verification failures. No held-out, different-site, perturbed Voltage or clock data were scored.

[Separate pre-score freeze](https://github.com/yochaiak/soul-research/issues/78#issuecomment-7952418786) · [Primary receipt](receipts/development-primary.json) · [Independent receipt](receipts/development-independent.json)

## Reproduce

Use CPython 3.11.13, libzstd and Zstandard CLI 1.5.7, the qualified translated Sprintz bridge, and the source ZIP pinned in the [development protocol](DEVELOPMENT-PROTOCOL.md). The bridge can be rebuilt with the [pinned upstream and original bridge](../soul-compress-002/paid-residual/sprintz/README.md) and the exact compiler and flags in the protocol.

`development.py` and its independent check are frozen and name the synthetic stage by an earlier commit number. The present one is `5259b8635340029d1f55085e1d737c4ec4fbb482`. `git replace` links it, only in your own clone.

```sh
cd reproductions/soul-compress-012
shasum -a 256 -c development-protocol.sha256
python3.11 -B -m unittest -v test_development.py test_development_baselines.py test_predictive.py test_wire.py
frozen=5661e8d896a311fdac5b66ce74c2c6ffa78f5270
git replace -f "$(sed -n 's/^SYNTHETIC_REVISION = "\(.*\)"/\1/p' development.py)" 5259b8635340029d1f55085e1d737c4ec4fbb482
source=/path/to/uci.zip
bridge=/path/to/qualified/sprintz-bridge
scratch="$(mktemp -d)"
python3.11 -B development.py "$source" --sprintz-binary "$bridge" --frozen-commit "$frozen" \
  --scratch "$scratch/archives" --receipt "$scratch/primary.json"
python3.11 -B independent_development.py --source "$source" --sprintz-binary "$bridge" \
  --frozen-commit "$frozen" --scratch "$scratch/archives" --primary "$scratch/primary.json" \
  --receipt "$scratch/independent.json"
```
