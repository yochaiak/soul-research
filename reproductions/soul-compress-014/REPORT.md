# COMPRESS-014 whole-file layout transfer

An independently locked three-lane byte deinterleave followed by modulo-256 differences saved **195,465 complete bytes** versus identity plus the same Zstandard on two unseen whole photographs. The learned, direct conventional, order-zero and exhaustive development choices matched on all three profiles. The released SOUL Engine contributed **0 unique bytes**. The strongest registered ordinary comparator was smaller on all six unseen files.

The independent verifier restored all **98 evaluation archives** and all **96 development trial archives** byte for byte. Development and evaluation used disjoint real files. The two initial image transport failures and the separately frozen successful retry are preserved.

[Research #80](https://github.com/yochaiak/soul-research/issues/80) · [Protocol freeze](https://github.com/yochaiak/soul-research/issues/80#issuecomment-7953849673) · [Independently checked layout lock](https://github.com/yochaiak/soul-research/issues/80#issuecomment-7953873285) · [Transport amendment](https://github.com/yochaiak/soul-research/issues/80#issuecomment-7953947573)

## Whole-file archive bytes

| Unseen source | Source bytes | Engine, direct, order-zero and exhaustive | Engine-off | Strongest ordinary codec | Ordinary bytes |
| --- | ---: | ---: | ---: | --- | ---: |
| Sailboat color PPM | 786,447 | 573,951 | 730,872 | XZ delta distance 3 | 560,852 |
| Boats grayscale PGM | 414,758 | 290,627 | 329,171 | Exact PNM via PNG | 242,378 |
| Seattle weather CSV | 48,219 | 12,333 | 12,333 | bzip2 9 | 7,955 |
| Annual precipitation JSON | 266,265 | 109,101 | 109,101 | bzip2 9 | 81,535 |
| jq C source | 36,727 | 9,563 | 9,563 | Brotli 11 | 7,558 |
| GNU gzip 1.14 release xz | 885,748 | 885,798 | 885,798 | Literal | 885,764 |
| **Total** | **2,438,164** | **1,881,373** | **2,076,838** | | **1,786,042** |

The layout saved 156,921 bytes (21.47%) on Sailboat and 38,544 bytes (11.71%) on Boats against same-codec identity. Across the six, this amounts to **9.41%** saved versus Engine-off. The best ordinary archives saved a further **95,331 bytes**, so the released Engine result was 5.34% larger than the best registered ordinary mix. Both real table files, the source code and the already-compressed release used identity. The literal wrapper beat every compressor on the already-compressed input.

Every reported archive paid the 16-byte MLR1 header and original source CRC in full. Summed across the six files, the Engine archives paid 96 header bytes and 1,881,277 native payload bytes. Engine-off paid 96 and 2,076,742. The ordinary minimum paid 96 and 1,785,946. The winning exact PNG-based Boats archive paid 16 outer-header bytes, two bytes for its original header length, all 38 original PGM header bytes, and 242,322 PNG bytes. The Sailboat PNG control likewise paid 16 + 2 + 15 + 570,662 bytes, with both original PNM files reproduced exactly. No reconstruction profile or training object is required by a receiver.

## Learned structure and attribution

The photographed Hopper development file selected width three, no bit transpose and one modular difference stage. The selected archive paid 33,488 bytes, 6,318 below its identity baseline. All three eight-trial rankers found the same raster layout as the full 32-trial reference. The table profile learned from Palmer penguin observations chose identity at 3,306 bytes, and the code profile learned from CPython argparse chose identity at 23,796 bytes. Both portable profile choices were locked before the evaluation files were opened.

People supplied the profile assignments, 32 reversible compositions, exact proxy, pilot rules, codec and trial cap. Selection found the useful stride-three and delta composition from the whole development raster. This shows transfer of that representation to two independent image files, including a grayscale file. The byte transform is a conventional composition and its complete gain is available with order-zero nomination. Bit transposition and alternative widths were searched and none was selected. Nothing about the byte results establishes a newly discovered physical or semantic law.

The released Engine received **177 actual four-point fitting requests** across all 192 pilot windows. Fifteen windows rejected conflicting predecessor repeats before fitting, and all 177 eligible requests were inconsistent with an exact degree-at-most-two law. The direct conventional solver independently returned the same decisions. Repeat-previous supplied the residual score for both nominal rankers. Removing the released Engine alone, while keeping the matched conventional search, changed **zero bytes**. Removing layout acquisition as well, the Engine-off arm, increased both raster archives. The released Engine already provided the shipped exact-law operation and acquired no new capability in this study. The bridge is a pinned shared encoder dependency of 473,568 bytes and does not enter restoration.

## Compute and failures

| Submitted arm or ordinary minimum | Sum encode wall | Sum decode wall |
| --- | ---: | ---: |
| Engine-nominated layout | 78.89 ms | 65.02 ms |
| Same-information direct layout | 78.20 ms | 64.72 ms |
| Order-zero layout | 77.05 ms | 65.73 ms |
| Exhaustive development layout | 78.93 ms | 67.22 ms |
| Engine-off identity | 39.16 ms | 35.86 ms |
| Strongest ordinary choice per file | 225.33 ms | 76.31 ms |

Evaluation timings include the locked transform, whole-file codec and archive framing and exclude development. Native subprocess timings include startup. Median development fit time was 5.73 ms for the released Engine and 0.54 ms for the conventional fit, before common exact codec trials and proxy cost. Peak primary process RSS was 40.52 MiB in development and 43.95 MiB across the two evaluation executions. Maximum observed codec-child RSS was 73.61 MiB for encode and 15.39 MiB for decode. The Engine child reached 1.55 MiB. Independent peak RSS across all phases was 41.05 MiB. These are local single-run measurements on macOS arm64, with bounded sources and receiver settings recorded in the protocol and receipts.

The original evaluation had two HTTP 406 transport failures before either raster staged or scored. The independent original receipt records the two missing members and verifies all 64 admitted archives. A separately approved transport amendment changed only the identified request headers for those same URLs. The same-layout retry restored 34 of 34 archived files with zero failures. No native execution, byte accounting or reconstruction failed after source admission. The pre-score software checks also found the smaller inherited Zstandard window limit and corrected it to the frozen 1 MiB before any registered data opened. No existing withheld corpus was opened. The result applies to the six whole-file inputs and does not qualify M1's competitive product target.

## Receipts and reproduction

The exact [selection lock](receipts/selection-lock.json) is SHA-256 `a7a6d03477ad6510e2ffd342e01dc2bb6bc9e0942082d14c3fbb4e60b8ca3746`. These losslessly gzipped JSON files retain the original receipt bytes checked by the independent verifier.

| Scope | Primary | Independent |
| --- | --- | --- |
| Development candidates and locked choices | [Receipt](receipts/development-primary.json.gz) | [Receipt](receipts/development-independent.json.gz) |
| Original unseen evaluation and two transport failures | [Receipt](receipts/evaluation-original-primary.json.gz) | [Receipt](receipts/evaluation-original-independent.json.gz) |
| Two unchanged rasters under the retry amendment | [Receipt](receipts/evaluation-raster-retry-primary.json.gz) | [Receipt](receipts/evaluation-raster-retry-independent.json.gz) |

Use CPython 3.11.13, the pinned codec versions and the exact bridge from the [original protocol](PROTOCOL.md). The archived lock includes timing-dependent receipt hashes. For a fresh reproduction, derive and independently review the new lock before opening any evaluation files and use that lock in the evaluation command. Transport behavior may differ from the first frozen run.

The development phase and its audit accept only the original bridge build. A rebuild will normally [have a different digest](../soul-compress-013/EXTERNAL-REPORT.md#reproduce) and stop at the bridge identity check. The evaluation and raster-retry commands do not use the bridge, and the raster retry starts from the archived lock.

```sh
cd reproductions/soul-compress-014
frozen=a38858acf840fa88f92af165ef63d67859ede50a
scratch="$(mktemp -d)"
python3.11 -B run.py --phase development --frozen-commit "$frozen" --scratch "$scratch" --receipt "$scratch-dev.json"
python3.11 -B independent.py --phase development --frozen-commit "$frozen" --scratch "$scratch" \
  --primary "$scratch-dev.json" --receipt "$scratch-dev-independent.json"
lock="$(shasum -a 256 "$scratch/selection-lock.json" | cut -d ' ' -f 1)"
python3.11 -B run.py --phase evaluation --frozen-commit "$frozen" --lock-sha "$lock" \
  --scratch "$scratch" --receipt "$scratch-eval.json"
python3.11 -B independent.py --phase evaluation --frozen-commit "$frozen" --lock-sha "$lock" \
  --development-audit "$scratch-dev-independent.json" --scratch "$scratch" \
  --primary "$scratch-eval.json" --receipt "$scratch-eval-independent.json"
```

The exact retry at `47d69ee10e40ec38365126e6476547ac94fff6bf` binds the archived original receipts and lock, which can be unpacked with gzip for verification. [Amendment procedure](RESUME.md)

The two frozen retry programs name the protocol commit by an earlier number. The present one is `a38858acf840fa88f92af165ef63d67859ede50a`. The two `git replace` commands link them, only in your own clone.

```sh
original="$(mktemp -d)"
retry="$(mktemp -d)"
amendment=47d69ee10e40ec38365126e6476547ac94fff6bf
earlier="$(sed -n 's/^BASE = "\(.*\)"/\1/p' verify_resume.py)"
git replace -f "$earlier" a38858acf840fa88f92af165ef63d67859ede50a
git replace -f "$amendment" "$(git cat-file commit "$amendment" |
  sed "s/^parent .*/parent $earlier/" | git hash-object -t commit -w --stdin)"
cp receipts/selection-lock.json "$original/selection-lock.json"
gzip -dc receipts/evaluation-original-primary.json.gz > "$original/primary.json"
gzip -dc receipts/evaluation-original-independent.json.gz > "$original/audit.json"
gzip -dc receipts/development-independent.json.gz > "$original/development-audit.json"
python3.11 -B resume_raster.py --amendment-commit "$amendment" --original-scratch "$original" \
  --scratch "$retry" --original-primary "$original/primary.json" --original-audit "$original/audit.json" \
  --receipt "$retry-primary.json"
python3.11 -B verify_resume.py --amendment-commit "$amendment" --original-scratch "$original" \
  --scratch "$retry" --original-primary "$original/primary.json" --original-audit "$original/audit.json" \
  --development-audit "$original/development-audit.json" --primary "$retry-primary.json" \
  --receipt "$retry-independent.json"
```
