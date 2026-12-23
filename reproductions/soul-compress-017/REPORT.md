# COMPRESS-017 · Portable zero-fit causal rules

**The portable rule reduced the cross-file loss but did not remove it.** A rule chosen on a donor file and applied unchanged made five unseen whole files **10,551 bytes (0.87%) smaller** than no transform. The fixed grid from the same donors made the same files 2,527 to 5,358 bytes larger.

- **The saving comes from one file.** Tank2 saved 12,652 bytes, and it has the same format and dimensions as its donor. On the BMP, the same rule cost 2,101 bytes (12.3%). The other three files did not change.
- **The gate never helped on any recipient.** No donor chose it. Forced on, it cost 1,257 bytes more than the same lag without a gate.
- **The released Engine contributed 0 bytes.**
- **An ordinary codec was smaller on every file**, by 34,745 bytes in total.

Independent verification reproduced all **515 prefix prices** and restored all **136 whole-file archives** exactly. No arm failed.

[Research #97](https://github.com/yochaiak/soul-research/issues/97) · [Protocol freeze](https://github.com/yochaiak/soul-research/issues/97#issuecomment-7990042834) · [Independent approval](https://github.com/yochaiak/soul-research/issues/97#issuecomment-7992048693) · [Donor lock](https://github.com/yochaiak/soul-research/issues/97#issuecomment-7993344844) · [Adaptation lock](https://github.com/yochaiak/soul-research/issues/97#issuecomment-7993396455) · [Engine attribution #40](https://github.com/yochaiak/soul-engine/issues/40)

## Whole-file sizes

*No transform* is the protocol's identity rule with the Engine off. *Zero-fit* rules were chosen on a donor and never used recipient bytes. *Adapted* grids were chosen from each recipient's first 16,384 bytes. All of these use Zstandard level 3. All sizes are complete archives in bytes.

Four *choosers* pick a rule from the same candidates: the released Engine, a direct solver for the same fit, order-zero (byte frequencies only) and exact (prices every candidate). The first three may price eight candidates each.

| Recipient | Original | No transform | Portable zero-fit, all four choosers | Fixed-grid zero-fit, Engine/direct | Fixed-grid zero-fit, order-zero/exact | Adapted grid, Engine/direct | Adapted grid, order-zero/exact | Strongest ordinary codec |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Tank2 grayscale PGM | 262,182 | 195,503 | 182,851 | 184,125 | 185,899 | 184,134 | 185,927 | Brotli 11 · 171,377 |
| libjpeg-turbo BMP | 34,614 | 17,060 | 19,161 | 30,965 | 32,022 | 17,060 | 17,060 | XZ 6 · 11,496 |
| Monkey 16-bit PPM | 202,955 | 202,994 | 202,994 | 202,994 | 202,994 | 202,994 | 202,994 | Brotli 11 · 190,966 |
| Gapminder JSON | 75,201 | 10,725 | 10,725 | 10,725 | 10,725 | 10,725 | 10,725 | bzip2 9 · 7,178 |
| GNU patch xz release | 783,756 | 783,807 | 783,807 | 783,807 | 783,807 | 783,807 | 783,807 | Literal · 783,776 |
| **Total** | **1,358,708** | **1,210,089** | **1,199,538** | **1,212,616** | **1,215,447** | **1,198,720** | **1,200,513** | **1,164,793** |

Change against no transform:

| Recipient | Portable zero-fit | Fixed-grid zero-fit, Engine/direct | Fixed-grid zero-fit, order-zero/exact | Adapted grid, Engine/direct | Adapted grid, order-zero/exact |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tank2 grayscale PGM | −12,652 | −11,378 | −9,604 | −11,369 | −9,576 |
| libjpeg-turbo BMP | +2,101 | +13,905 | +14,962 | 0 | 0 |
| Monkey 16-bit PPM | 0 | 0 | 0 | 0 | 0 |
| Gapminder JSON | 0 | 0 | 0 | 0 | 0 |
| GNU patch xz release | 0 | 0 | 0 | 0 | 0 |
| **Total** | **−10,551** | **+2,527** | **+5,358** | **−11,369** | **−9,576** |

Every archive pays 20 outer bytes: seven for the rule and 13 for the format, codec, length and CRC32. Seed bytes are inside the paid payload. Decoding needs no donor file, fitted model or Engine.

## What transferred and what did not

| Donor | Serves | Portable choice, all four choosers | Fixed-grid choice, Engine/direct | Fixed-grid choice, order-zero/exact |
| --- | --- | --- | --- | --- |
| Barbara grayscale PGM | Three images | Lag 1 | Vertical, row 512 | Both axes, step 1, row 512 |
| fMRI observations CSV | JSON | No transform | No transform | No transform |
| GNU ed lzip release | xz release | No transform | No transform | No transform |

- **Same format as the donor:** on Tank2 the portable rule saved more than the fixed grid, and 1,283 to 3,076 bytes more than the grid adapted to Tank2's own prefix.
- **Different format:** on the BMP every donor rule made the file larger. The portable rule lost 2,101 bytes, against 13,905 to 14,962 for the fixed grid. Adaptation chose no transform there and lost nothing. No plain lag from 1 to 32 makes this file smaller, so the kind of image matters too.
- **No change:** Zstandard 3 stored the 16-bit PPM and the xz release uncompressed under every rule tested. The PPM could have shown a gain. In a check made after the study, a plain lag of 6 bytes, one pixel of that file, gave 191,836 bytes, 11,158 fewer than no transform. No plain lag from 1 to 32 made the xz release smaller.
- **Refusal by the donor:** the CSV and lzip donors chose no transform, so the chosen rules left their recipients unchanged.

Recipient adaptation finished close to the portable rule in total: 818 bytes smaller with the Engine/direct choice, 975 larger with the order-zero/exact choice.

**A cheaper prefix did not mean a cheaper file.** On Tank2's own prefix, both axes cost 661 bytes less than vertical alone. On the whole file they cost 1,793 bytes more.

COMPRESS-016 lost 165,825 bytes to fixed-grid transfer, but on different files. The fair comparison is with the fixed grid on these same files, where the portable rule was 13,078 to 15,909 bytes smaller.

## Plain lag, gate and gate removed

These controls apply each donor's best plain lag and best gated lag, even where the donor preferred no transform.

| Recipient | Lag | Gate | No transform | Plain lag | Gated lag | Same lag, gate removed | Cost of the gate | Bytes the gate allowed to be predicted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tank2 grayscale PGM | 1 | 64 | 195,503 | 182,851 | 183,282 | 182,851 | +431 | 262,043 of 262,180 (99.9%) |
| libjpeg-turbo BMP | 1 | 64 | 17,060 | 19,161 | 19,943 | 19,161 | +782 | 23,429 of 34,612 (67.7%) |
| Monkey 16-bit PPM | 1 | 64 | 202,994 | 202,994 | 202,994 | 202,994 | 0 | 102,403 of 202,953 (50.5%) |
| Gapminder JSON | 1 | 32 | 10,725 | 12,592 | 12,636 | 12,592 | +44 | 62,331 of 75,199 (82.9%) |
| GNU patch xz release | 8 | 8 | 783,807 | 783,807 | 783,807 | 783,807 | 0 | 51,929 of 783,747 (6.6%) |
| **Total** |  |  | **1,210,089** | **1,201,405** | **1,202,662** | **1,201,405** | **+1,257** |  |

The gate cost bytes on three files and saved none. It was meant to switch prediction off where a lag stops working. On the BMP it did so for about a third of the bytes, and the archive still grew. Forcing a lag on the JSON cost 1,867 bytes plain and 1,911 gated. The CSV donor's choice of no transform avoided that loss.

A plain lag of *p* needs the last *p* restored bytes as decoder state. The gate needs *p* + 1 and the position. For these rules that is 1 to 9 bytes. The Python implementation keeps whole files in memory, as measured below.

## Engine attribution

| Difference in whole-file bytes | Tank2 | BMP | Monkey | JSON | xz | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Engine − direct, all three families | 0 | 0 | 0 | 0 | 0 | **0** |
| Engine − order-zero, portable transfer | 0 | 0 | 0 | 0 | 0 | **0** |
| Engine − order-zero, fixed-grid transfer | −1,774 | −1,057 | 0 | 0 | 0 | **−2,831** |
| Engine − order-zero, recipient adaptation | −1,793 | 0 | 0 | 0 | 0 | **−1,793** |

**The first row could not have been anything else.** Engine and direct solve the same exact fit, and the audit fails if they differ. This design cannot show a gain specific to the Engine. The approval recorded that limit before any source was opened.

**The savings over order-zero did not come from the Engine.** They rest on two decisions: Barbara's grid and Tank2's adaptation. In both, none of the 61 candidates had the four well-supported points an Engine fit needs, so the Engine was never called. A fallback score shared with the direct arm made the ranking. It placed the cheapest prefix layout 10th and 20th, outside the seven nominees it was allowed. The layout it settled for happened to be smaller on the whole file.

Over all 11 decisions, the order-zero shortlist contained the cheapest prefix layout 11 times. The Engine/direct shortlist contained it nine times. The Engine ran 171 exact fits, 66 on donors and 105 on recipients. All 171 were inconsistent, so no fitted law affected any ranking. The other 344 candidates had too little support to fit.

## Ordinary codecs

The smallest ordinary result for each file is in bold.

| Codec setting | Tank2 | BMP | Monkey | JSON | xz | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal | 262,202 | 34,634 | 202,975 | 75,221 | **783,776** | 1,358,808 |
| Zstandard 3 | 195,503 | 17,060 | 202,994 | 10,725 | 783,807 | 1,210,089 |
| Zstandard 19 | 189,572 | 12,244 | 200,899 | 7,918 | 783,807 | 1,194,440 |
| Brotli 5 | 191,778 | 14,679 | 198,607 | 9,787 | 783,781 | 1,198,632 |
| Brotli 11 | **171,377** | 11,959 | **190,966** | 7,466 | 783,781 | 1,165,549 |
| XZ 6 | 172,336 | **11,496** | 197,648 | 7,664 | 783,872 | 1,173,016 |
| XZ 9e | 171,872 | 11,656 | 197,648 | 7,672 | 783,872 | 1,172,720 |
| LZMA Alone 9e | 171,806 | 11,612 | 197,575 | 7,628 | 794,496 | 1,183,117 |
| bzip2 9 | 174,070 | 14,158 | 200,701 | **7,178** | 787,874 | 1,183,981 |
| XZ delta 16 | 203,448 | 26,504 | 198,336 | 16,188 | 783,872 | 1,228,348 |
| XZ delta 3 | 197,456 | 20,124 | 203,044 | 12,444 | 783,872 | 1,216,940 |
| PNG of the 8-bit PGM | 182,382 | – | – | – | – | – |
| Strongest per file | 171,377 | 11,496 | 190,966 | 7,178 | 783,776 | **1,164,793** |

Brotli 11 alone was 33,989 bytes smaller than the portable rule in total. Even one step up in ordinary effort, Zstandard 19 without any transform, was 5,098 bytes smaller. The PNG control pays two bytes for its header length, 38 original header bytes and 182,322 PNG bytes, plus the common 20.

## Time, memory and machine load

The times and loads come from a local log that is not in this repository.

| Step | Wall time | CPU time | Peak memory of the program | One-minute load, before → after |
| --- | ---: | ---: | ---: | ---: |
| Donor choices | 14.5 s | 9.9 s | 36.6 MiB | 20.9 → 22.1 |
| Donor audit | 12.9 s | 11.7 s | 27.0 MiB | 20.6 → 21.3 |
| Adaptation | 20.9 s | 14.4 s | 36.1 MiB | 20.6 → 21.0 |
| Adaptation audit | 16.9 s | 15.9 s | 30.8 MiB | 23.3 → 21.1 |
| Whole-file evaluation | 6.7 s | 5.8 s | 37.9 MiB | 17.6 → 17.3 |
| Full replay | 3.4 s | 3.0 s | 43.6 MiB | 17.3 → 17.8 |

**These times come from a busy machine:** a 14-core Apple M4 Pro on battery, running other work. The first and third steps also include downloads. Sizes and choices do not depend on load.

Summed over the five recipients, including native process start-up and excluding any search:

| Method | Encode | Decode |
| --- | ---: | ---: |
| Portable zero-fit, Engine | 58.07 ms | 66.29 ms |
| Fixed-grid zero-fit, Engine | 58.35 ms | 64.65 ms |
| Adapted grid, Engine | 60.15 ms | 63.36 ms |
| Forced plain lag | 91.34 ms | 124.92 ms |
| Forced gated lag | 239.44 ms | 225.74 ms |
| Same lag, gate removed | 89.15 ms | 107.25 ms |
| No transform | 51.92 ms | 52.08 ms |
| Strongest ordinary codec per file | 880.77 ms | 33.70 ms |

- **Search:** the three donors took 11.4 s and the five recipients 16.0 s. Zero-fit transfer needs no search on a recipient.
- **Ranking:** Engine and direct share 955.35 ms of preparation. On top of that, Engine fitting took 35.16 ms and direct fitting 2.02 ms for the same answers. Order-zero needed 73.33 ms in all. The exact prefix prices took 6.04 s.
- **Codec processes:** peak memory was 73.0 MiB while encoding and 11.9 MiB while decoding. The Engine process peaked at 1.8 MiB.

## Verification and failures

No download, execution, accounting or restoration step failed. All 136 planned archives exist and restore exactly.

- The frozen verifier rederived every candidate, ranking, price and choice, and restored every archive. Each approval receipt's digest was published with its lock and matches the digest recorded by the next phase.
- A second implementation, written by the reviewer and sharing no code with the study, reproduced the same 515 prices and choices and restored the same 136 archives.
- Gate counts and totals across files are not compared by the frozen verifier. Both were checked separately and agree.

The scientific failures are:

1. The portable rule still lost bytes on a recipient in a different format.
2. The gate never saved a byte on any recipient.
3. Fixed-grid transfer lost in total again.
4. No Engine fit was usable, and the Engine added nothing.
5. No tested rule beat the strongest ordinary codec on any file.

## Limits and corrections

- **Small sample:** one donor photo decides all three image recipients, and the chosen rules changed the size of only two files. This does not show that the rule works across formats.
- **Similar pair:** Tank2 and Barbara come from the same website. Both are 512 × 512 8-bit PGMs with the same 38-byte header.
- **Correction to the source description:** the frozen protocol and registry call the BMP a photograph. It is a 120 × 96 crop of dithered computer graphics. This was noticed after scoring. The frozen files are unchanged, and no byte, choice or gate depends on the label. The label is part of why the file was given to the photo donor.
- **Source identity:** four sources were pinned by size only. The two GNU releases match the SHA-256 that Homebrew published for those versions. The two PGM files have no such check. The digests of all eight captured files are in the lock comments.
- **Unequal families:** the exact choosers searched 17 portable candidates but 49 to 61 grid layouts.
- **Independence:** the reviewer was a separate AI agent on the same machine. This is not an outside replication.

After the fact, keeping the smaller of the portable rule and no transform for each file would total 1,197,437 bytes, 12,652 below no transform, with no file made larger. This is arithmetic on finished archives, not a tested arm.

## Receipts and reproduction

| Scope | Primary | Independent | Lock |
| --- | --- | --- | --- |
| Donor prefixes | [Gzipped JSON](receipts/donor-primary.json.gz) | [Gzipped JSON](receipts/donor-independent.json.gz) | [Donor lock](receipts/donor-lock.json) |
| Recipient-prefix adaptation | [Gzipped JSON](receipts/adapt-primary.json.gz) | [Gzipped JSON](receipts/adapt-independent.json.gz) | [Adaptation lock](receipts/adapt-lock.json) |
| Whole-file evaluation | [Gzipped JSON](receipts/evaluate-primary.json.gz) | [Gzipped JSON](receipts/evaluate-independent.json.gz) | Both locks |

SHA-256 of the uncompressed evaluation receipts: primary `3b4cf830255cede802ff5696d1d88d3a96087a630f83b510be429418228c5a04`, independent `65a3cf1d6ba235eddef63fb9bc2f51acc3ceede3ebf38794ff582ae54c85cb89`. The donor and adaptation digests are in their lock comments.

Use CPython 3.11.13 and the exact dependencies in the [protocol](PROTOCOL.md). Approve and publish each new lock before going on. Fresh receipts contain fresh timings, so their digests will differ. [Source registry](sources.json)

The donor and adaptation phases accept only the original bridge build. A rebuild will normally [have a different digest](../soul-compress-013/EXTERNAL-REPORT.md#reproduce), and these commands will then stop at the bridge check.

No source file is in this repository. GNU ed and GNU patch are under the GPL, and the Gapminder file is CC BY 4.0. The Monkey image is the libjpeg-turbo maintainer's own, under that project's licenses, which make no separate statement about the BMP. No license was found for the fMRI CSV, Barbara or Tank2.

```sh
cd reproductions/soul-compress-017
frozen=0005bafcbd165a190faf67a86055bfb92297dc85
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
