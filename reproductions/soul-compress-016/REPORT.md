# COMPRESS-016 · Blind alignment and zero-fit transfer

**Zero-fit transfer increased complete size by 165,825 bytes (17.27%)** versus identity plus Zstandard across five unseen whole files. **Recipient-prefix adaptation saved 73,194 bytes (7.62%)** with exact-prefix or order-zero selection. Paired tests showed useful two-axis predictors on two images. Using the selected origins cost six extra bytes in total versus keeping those same layouts at origin zero.

The released Engine and its same-information direct comparator tied on both transfer and adaptation. Independent verification reproduced **467 paid prefix prices** and restored all **123 whole-file archives** exactly, with zero operational or replay failures.

[Research #94](https://github.com/yochaiak/soul-research/issues/94) · [Protocol freeze](https://github.com/yochaiak/soul-research/issues/94#issuecomment-7954741814) · [Donor approval](https://github.com/yochaiak/soul-research/issues/94#issuecomment-7954773872) · [Adaptation approval](https://github.com/yochaiak/soul-research/issues/94#issuecomment-7954806981) · [Engine attribution #40](https://github.com/yochaiak/soul-engine/issues/40)

## Whole-file sizes

| Recipient | Original bytes | Engine-off | Zero-fit transfer, all four choosers | Adapted Engine/direct | Adapted order-zero/exact | Strongest ordinary with informed controls |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Baboon color PPM | 720,057 | 249,533 | 432,159 | 249,533 | 249,533 | bzip2 9 · 168,917 |
| Crowd grayscale PGM | 262,182 | 197,565 | 198,229 | 153,269 | 153,269 | Informed axes at origin zero · 153,244 |
| Shira Bird color BMP | 82,998 | 83,034 | 65,569 | 65,291 | **54,136** | XZ delta 3 · 60,624 |
| Fuel-economy JSON | 100,492 | 10,040 | 10,040 | 10,040 | 10,040 | bzip2 9 · 5,789 |
| GNU bc gzip release | 419,850 | 419,895 | 419,895 | 419,895 | 419,895 | Literal · 419,870 |
| **Total** | **1,585,579** | **960,067** | **1,125,892** | **898,028** | **886,873** | **808,444** |

The best native codec on Crowd was bzip2 at 154,329 bytes. The native-only minimum across all five files was 809,529 bytes. Including the informed fixed geometry reduced the reference aggregate to 808,444 bytes. Adapted exact-prefix remained 78,429 bytes larger than that reference overall and beat it on Shira Bird by 6,488 bytes (10.70%). The constrained Engine/direct adaptation saved 62,039 bytes versus Engine-off and was 11,155 bytes larger than the cheaper order-zero chooser, entirely on that BMP.

All archives pay 20 outer bytes, including seven transform bytes and 13 bytes for the remaining envelope and source integrity. Across the five recipients, every method pays 100 envelope bytes, including 35 transform bytes. Zero-fit pays 1,125,792 native payload bytes, adapted exact-prefix pays 886,773, and Engine-off pays 959,967. Original prefix, row and boundary anchors live inside the paid compressed payload. Decoding needs no donor file, discovered model, training state, source type or Engine installation. In the native PNM-to-PNG control, Baboon pays an additional native two-byte extent and 57 original header bytes alongside 522,167 PNG bytes. Crowd pays two bytes plus 38 original header bytes and 156,365 PNG bytes. Each also pays the common 20-byte envelope.

## Alignment and multiple axes

| Applied to adapted exact-prefix winner | Crowd PGM | Shira Bird BMP | Five-file total |
| --- | ---: | ---: | ---: |
| Selected two-axis program | 153,269 | 54,136 | 886,873 |
| Same axes at origin zero | 153,244 | 54,155 | 886,867 |
| Same origin and horizontal step only | 164,002 | 68,626 | 912,096 |
| Same origin and vertical row stride only | 163,219 | 66,331 | 909,018 |

On Crowd, blind selection recovered origin 38, step 1 and a 512-byte row, all exact matches to the post-lock format assessment. Its two-axis program reduced the archive by 10,733 bytes relative to horizontal prediction and 9,950 relative to vertical prediction. Origin zero was 25 bytes cheaper with the same axes. On Shira Bird the Engine and direct shortlist chose origin 54, step 3 and a 576-byte row, agreeing exactly with its native offset, byte step and row stride. Order-zero and exact prefix selection paid for origin 51, step 1 and the same row length. That program saved 14,490 bytes versus horizontal alone and 12,195 versus vertical alone, and saved 19 bytes versus zero origin. An accurately recovered physical origin or channel step can have a higher paid compression cost than another reversible description.

Inside rows away from anchors, composed differences encode the modular rectangle `x[i]−x[i−p]−x[i−q]+x[i−p−q]`, where p is the horizontal step and q the row size. The authored grammar resets the horizontal predictor by row from the candidate origin. It pays each field and preserves exact ragged endings. Baboon selected identity on its observed prefix. Its post-lock format-informed two-axis mode was much larger than identity, reinforcing the need for a paid refusal. The two non-image files selected identity at both gates.

## Zero-fit and Engine attribution

The airplane donor blindly learned a horizontal program at origin 59, step 3 and row 1,536, then all four transfer choosers locked exactly that description. On recipients it saved 17,465 bytes on Shira Bird, cost 664 extra on Crowd and 182,626 extra on Baboon. The taxi and GNU which donors selected identity, which tied Engine-off on their structured and gzip recipients. The donor-to-recipient assignment was supplied by people and committed before input access. Donor layout parameters were fixed and independently checked before recipient transport. Recipient-prefix adaptation had a separate approved lock and could not alter any zero-fit choice. All files were scored whole.

There were 168 independently reproduced donor prefix prices and 299 adaptation prices. The geometric scan tested 4,096 byte periods with a common sample of 512 pairs and 1,290 candidate origins across the ten pairs of axes per file. Both measured phases used eight exact prices per matched shortlist with identity guaranteed, and a full exact reference. Across both stages, 334 layout candidates lacked modal support. The released SOUL Engine made 38 donor and 95 adaptation exact-fit requests. All 133 were inconsistent, and no accepted law entered the ranking. Direct rational fitting independently reached the same decisions and equal byte totals. The released Engine contributed **0 bytes**. The order-zero gain on BMP is a ranker difference under the matched trial allowance, not a benefit attributed to Engine.

## Resource measurements and verification

| Method | Sum whole encode wall | Sum whole decode wall |
| --- | ---: | ---: |
| Zero-fit Engine | 72.39 ms | 77.66 ms |
| Adaptation Engine | 60.18 ms | 63.99 ms |
| Adaptation direct | 59.10 ms | 62.75 ms |
| Adaptation order-zero | 58.98 ms | 63.06 ms |
| Adaptation exact-prefix | 59.25 ms | 62.66 ms |
| Engine-off identity | 41.19 ms | 33.83 ms |
| Strongest native codec per file | 80.44 ms | 48.24 ms |
| Strongest ordinary including informed geometry | 90.13 ms | 68.29 ms |

Whole archive times exclude prefix discovery and include native subprocess startup. The geometry step took 5.928 s summed on donors and 10.022 s on adaptation. Native exact prefix pricing took another 0.936 s and 1.670 s respectively. Released Engine fit time was 6.690 and 12.144 ms by stage, versus 0.362 and 0.799 ms for direct fitting. Primary parent RSS peaked at 39.11 MiB on donors, 40.20 MiB on adaptation and 38.91 MiB on whole evaluation. Maximum whole encode and decode codec child RSS were 72.25 and 15.19 MiB. Independent peak RSS was 42.09 MiB across the experiment. These are single measured runs under the frozen local receiver.

The independent verifier checked arrival after the donor lock, distinct original source bytes, the causal availability of both approvals, all prefix rank and price proofs, native codec identity, complete header and payload accounting and full original byte equality. All 123 archives passed. No transport, execution, byte accounting or restoration failures occurred. Scientific failures include aggregate zero-fit transfer, no unique released Engine benefit, and no aggregate byte gain from selected origins over their exact paired zero-origin controls.

## Receipts and reproduction

| Scope | Primary | Independent | Frozen layout lock |
| --- | --- | --- | --- |
| Donor prefixes | [Gzipped JSON](receipts/donor-primary.json.gz) | [Gzipped JSON](receipts/donor-independent.json.gz) | [Donor lock](receipts/donor-lock.json) |
| Recipient-prefix adaptation | [Gzipped JSON](receipts/adapt-primary.json.gz) | [Gzipped JSON](receipts/adapt-independent.json.gz) | [Adaptation lock](receipts/adapt-lock.json) |
| Whole-file evaluation | [Gzipped JSON](receipts/evaluate-primary.json.gz) | [Gzipped JSON](receipts/evaluate-independent.json.gz) | Both locks |

Use CPython 3.11.13, the precise dependencies in the [protocol](PROTOCOL.md), and independently approve each new lock before proceeding. Fresh receipts contain fresh timing and custody hashes. [Source registry](sources.json)

The donor phase accepts only the original bridge build. A rebuild will normally [have a different digest](../soul-compress-013/EXTERNAL-REPORT.md#reproduce), and these commands will then stop at the bridge check.

```sh
cd reproductions/soul-compress-016
frozen=bd5f8e07582e56bcc7faf466dc4e2ff3066f84b1
scratch="$(mktemp -d)"
python3.11 -B run.py --phase donor --frozen-commit "$frozen" --scratch "$scratch" --receipt "$scratch-donor.json"
python3.11 -B independent.py --phase donor --frozen-commit "$frozen" --scratch "$scratch" \
  --primary "$scratch-donor.json" --receipt "$scratch-donor-independent.json"
donor="$(shasum -a 256 "$scratch/donor-lock.json" | cut -d ' ' -f 1)"
python3.11 -B run.py --phase adapt --frozen-commit "$frozen" --scratch "$scratch" \
  --donor-sha "$donor" --donor-audit "$scratch-donor-independent.json" --receipt "$scratch-adapt.json"
python3.11 -B independent.py --phase adapt --frozen-commit "$frozen" --scratch "$scratch" \
  --donor-sha "$donor" --donor-audit "$scratch-donor-independent.json" \
  --primary "$scratch-adapt.json" --receipt "$scratch-adapt-independent.json"
adapt="$(shasum -a 256 "$scratch/adapt-lock.json" | cut -d ' ' -f 1)"
python3.11 -B run.py --phase evaluate --frozen-commit "$frozen" --scratch "$scratch" \
  --donor-sha "$donor" --donor-audit "$scratch-donor-independent.json" \
  --adapt-sha "$adapt" --adapt-audit "$scratch-adapt-independent.json" --receipt "$scratch-eval.json"
python3.11 -B independent.py --phase evaluate --frozen-commit "$frozen" --scratch "$scratch" \
  --donor-sha "$donor" --donor-audit "$scratch-donor-independent.json" \
  --adapt-sha "$adapt" --adapt-audit "$scratch-adapt-independent.json" \
  --primary "$scratch-eval.json" --receipt "$scratch-eval-independent.json"
```
